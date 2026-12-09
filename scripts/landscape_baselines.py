"""Reproduce scope-specific comparison baselines from committed OSS publications."""

from hashlib import sha1
import io
import json
import os
from pathlib import Path
import re
import subprocess
import tarfile
import tempfile

ROOT = Path(__file__).resolve().parents[1]
STORE = 'oss-landscapes/upstream-monitor'
POINTER = STORE + '/latest.json'
PROFILE = './contracts/workers/upstream-monitor/profiles_oss_landscapes'


def git(*args):
    env = {k: v for k, v in os.environ.items() if not k.startswith('GIT_')}
    env.update(GIT_NO_REPLACE_OBJECTS='1', GIT_GRAFT_FILE=os.devnull, GIT_NO_LAZY_FETCH='1')
    return subprocess.check_output(['git', '-c', 'advice.graftFileDeprecated=false', *args], cwd=ROOT, env=env)


def read(tree, path):
    entry = git('ls-tree', tree, '--', path).split(b'\t', 1)[0].split()
    if len(entry) != 3 or entry[:2] != [b'100644', b'blob']:
        raise ValueError(f'expected retained regular file: {tree}:{path}')
    return git('cat-file', 'blob', entry[2])


def unique(pairs):
    obj = dict(pairs)
    if len(pairs) != len(obj):
        raise ValueError('duplicate JSON member')
    return obj


def decode(data):
    return json.loads(data, object_pairs_hook=unique)


def vet(package, definition, value, root):
    # Export equality requires all contract-implied fields to be in the input.
    env = {**os.environ, 'CUE_REGISTRY': 'none'}
    result = subprocess.check_output(['cue', 'export', package, 'json:', '-', '-d', definition],
                                     cwd=root, env=env, input=json.dumps(value, allow_nan=False).encode())
    if decode(result) != value:
        raise ValueError(f'incomplete {definition}')


def verify(publication, tip):
    pointer = decode(read(publication, POINTER))
    run = pointer['run_id']
    if not re.fullmatch(r'[0-9]{8}T[0-9]{6}Z', run):
        raise ValueError('invalid run ID')
    directory = f'{STORE}/runs/{run}'
    # The native bundle becomes immutable when its manifest is created.
    # The pointer can advance in a later commit.
    creations = git('log', '--full-history', '--diff-filter=A', '--format=%H',
                    publication, '--', f'{directory}/manifest.json').decode().split()
    if len(creations) != 1:
        raise ValueError(f'expected a unique original manifest: {run}')
    tree = git('rev-parse', f'{tip}:{directory}')
    seal = creations[0]
    touched = git('log', '--ancestry-path', '--full-history', '--format=%H',
                  f'{seal}..{tip}', '--', directory).decode().split()
    if any(git('ls-tree', rev, '--', directory) != git('ls-tree', seal, '--', directory)
           for rev in [publication, tip, *touched]):
        raise ValueError(f'historical bundle changed: {run}')
    manifest = decode(read(tip, f'{directory}/manifest.json'))
    required = {'report.md', 'summary.md', 'evidence.json'}
    if {a['filename'] for a in manifest['artifacts']} != required:
        raise ValueError('unexpected artifact inventory')
    evidence_bytes = None
    for artifact in manifest['artifacts']:
        raw = read(tip, f"{directory}/{artifact['filename']}")
        blob = sha1(f'blob {len(raw)}\0'.encode() + raw).hexdigest()
        if blob != artifact['gitBlobSHA']:
            raise ValueError(f"artifact differs: {artifact['filename']}")
        if artifact['filename'] == 'evidence.json':
            evidence_bytes = raw
    evidence = decode(evidence_bytes)
    vet(PROFILE, '#SealedRun', dict(pointer=pointer, manifest=manifest, evidence=evidence), ROOT)
    if 'publication_revision' in pointer:
        revision = pointer['publication_revision']
        git('merge-base', '--is-ancestor', revision, publication)
        if git('rev-parse', f'{revision}:{directory}') != tree:
            raise ValueError('publication revision does not identify the sealed bundle')
    git('merge-base', '--is-ancestor', manifest['subject_revision'], publication)
    revision = evidence['authority_revision']
    git('merge-base', '--is-ancestor', revision, publication)
    # Evaluate the original authority, registration embeds and task bindings
    # using local CUE. No historical Python or shell program is executed.
    with tempfile.TemporaryDirectory() as tmp:
        archive = git('archive', revision, '--', '*.cue', 'monitoring/oss-landscapes/*/registration.json')
        with tarfile.open(fileobj=io.BytesIO(archive)) as tar:
            if any(not (item.isdir() or item.isfile()) for item in tar):
                raise ValueError('unexpected historical authority file type')
            tar.extractall(tmp, filter='data')
        vet('.', '#LandscapeRun', evidence, tmp)
    return evidence


def advance(prior, evidence):
    run = evidence['run_id']
    for key in list(prior):
        if key not in evidence['results']:
            del prior[key]
    for scope, result in evidence['results'].items():
        sources = sorted(result['registration']['sources'])
        if scope in prior and prior[scope]['sources'] != sources:
            del prior[scope]
        status = result['status']
        if status == 'coverage_gap':
            continue
        previous = prior.get(scope)
        if status == 'baseline':
            if previous:
                raise ValueError(f'repeated baseline for {scope}')
        elif not previous or result['baselineRun'] != previous['run']:
            raise ValueError(f'wrong scope baseline for {scope}')
        prior[scope] = {'run': run, 'sources': sources}


def publications(tip):
    """Recover pointer transitions, including publications integrated on side branches."""
    runs_path = STORE + '/runs'
    directories = set()
    if git('ls-tree', tip, '--', runs_path):
        listing = git('ls-tree', '-z', '--name-only', f'{tip}:{runs_path}')
        directories = {name.decode() for name in listing.split(b'\0') if name}
    commits = git('log', '--full-history', '--reverse', '--topo-order', '--format=%H',
                  tip, '--', POINTER).decode().split()
    by_run = {}
    for commit in commits:
        raw = read(commit, POINTER)
        run = decode(raw)['run_id']
        for parent in git('rev-list', '--parents', '-n', '1', commit).decode().split()[1:]:
            if git('ls-tree', parent, '--', POINTER) and decode(read(parent, POINTER))['run_id'] > run:
                raise ValueError(f'publication pointer rolled back: {run}')
        if run in by_run:
            origin, first = by_run[run]
            if raw != first or git('rev-parse', f'{commit}:{STORE}/runs/{run}') != git(
                    'rev-parse', f'{origin}:{STORE}/runs/{run}'):
                raise ValueError(f'conflicting historical publication: {run}')
        else:
            by_run[run] = (commit, raw)
    if directories != by_run.keys():
        raise ValueError('stored run inventory differs from committed publication history')
    if by_run and decode(read(tip, POINTER))['run_id'] != max(by_run):
        raise ValueError('latest does not select the newest publication')
    return [by_run[run][0] for run in sorted(by_run)]


def baselines():
    if git('rev-parse', '--is-shallow-repository').strip() != b'false':
        raise ValueError('complete publication history required')
    tip = git('rev-parse', 'HEAD').decode().strip()
    prior = {}
    for publication in publications(tip):
        advance(prior, verify(publication, tip))
    schedule = json.loads(subprocess.check_output(['cue', 'export', '.', '-e', 'landscapeSchedule'], cwd=ROOT))
    return {scope: prior[scope]['run'] if scope in prior and prior[scope]['sources'] == sorted(r['sources']) else None
            for scope, r in schedule['landscapes'].items()}


if __name__ == '__main__':
    print(json.dumps(baselines(), sort_keys=True, indent=2))
