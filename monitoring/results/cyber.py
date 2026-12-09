"""Read sealed Cyber evidence from a single committed publication history."""
from hashlib import sha1, sha256
from importlib import import_module

from .cyber_authority import declared_sources
from .project import cue_export, decode, retained_file, retained_git

PUBLICATION = "projects/cyber-incidents/upstream-monitor"
STREAMS = {"global-cyber-incidents", "canadian-surveillance"}


def exact_schema(definition, obj):
    if cue_export(definition, obj) != obj:
        raise ValueError("incomplete native Cyber publication")


def verified_bundle(revision, run_id):
    directory = f"{PUBLICATION}/runs/{run_id}"
    path = f"{directory}/manifest.json"
    additions = retained_git("log", "--diff-filter=A", "--format=%H", revision, "--", path).decode().splitlines()
    if len(additions) != 1:
        raise ValueError("expected one originating Cyber publication")
    commit = additions[0]
    if retained_git("diff", "--name-only", commit, revision, "--", directory):
        raise ValueError("sealed Cyber publication was modified")
    raw = retained_file(commit, path)
    manifest = decode(raw)
    exact_schema("#CyberManifest", manifest)
    if manifest["run_id"] != run_id:
        raise ValueError("Cyber manifest run differs from path")
    at_seal = decode(retained_file(commit, f"{PUBLICATION}/latest.json"))
    exact_schema("#CyberPointer", at_seal)
    if at_seal["run_id"] != run_id or at_seal["authority_revision"] != manifest["authority_revision"]:
        raise ValueError("Cyber bundle lacks its native publication pointer")
    retained_git("merge-base", "--is-ancestor", manifest["authority_revision"], commit)
    evidence = None
    for ref in manifest["artifacts"]:
        data = retained_file(commit, f"{directory}/{ref['filename']}")
        header = f"blob {len(data)}\0".encode("ascii")
        if sha1(header + data).hexdigest() != ref["gitBlobSHA"]:
            raise ValueError(f"Cyber artifact digest mismatch: {ref['filename']}")
        if ref["kind"] == "evidence":
            evidence = decode(data)
    exact_schema("#CyberEvidence", evidence)
    if (evidence["run_id"] != run_id or evidence["authority_revision"] != manifest["authority_revision"]
            or manifest["subject_revision"] != evidence["authority_revision"]):
        raise ValueError("Cyber manifest and evidence identities differ")
    catalog = declared_sources(manifest["authority_revision"], manifest, evidence, at_seal)
    previous = evidence["previous_run"]
    if previous is not None and previous >= run_id:
        raise ValueError("invalid Cyber predecessor order")
    pointer_path = f"{PUBLICATION}/latest.json"
    parent = commit + "^"
    predecessor = None
    if retained_git("ls-tree", parent, "--", pointer_path):
        prior = decode(retained_file(parent, pointer_path))
        exact_schema("#CyberPointer", prior)
        predecessor = prior["run_id"]
    if previous != predecessor:
        raise ValueError("Cyber predecessor differs from the prior publication pointer")

    # The native publisher owns all rendered reports and stream views. First
    # verify declared byte digests above, then independently reproduce its seal.
    publisher = import_module("projects.cyber-incidents.upstream-monitor.publish")
    template = retained_file(commit, "projects/cyber-incidents/.agents/report-template.md")
    files, expected_pointer = publisher.checked_run(evidence, template=template.decode())
    if expected_pointer != at_seal:
        raise ValueError("native Cyber publication pointer differs")
    for filename, expected in files.items():
        if retained_file(revision, str(filename)) != expected:
            raise ValueError(f"native Cyber projection differs: {filename}")
    prefix = f"https://github.com/fatb4f/factory/blob/{commit}/{directory}/"
    return {
        "historicalSources": catalog, "manifest": manifest, "evidence": evidence, "evidenceURI": prefix + "evidence.json",
        "artifact": {"uri": prefix + "manifest.json", "sha256": sha256(raw).hexdigest()},
    }


def sealed_bundles():
    if retained_git("rev-parse", "--is-shallow-repository").strip() != b"false":
        raise ValueError("Cyber seal provenance requires complete Git history")
    revision = retained_git("rev-parse", "HEAD").decode().strip()
    pointer_path = f"{PUBLICATION}/latest.json"
    raw_pointer = retained_file(revision, pointer_path)
    runs = retained_git("ls-tree", "--name-only", f"{revision}:{PUBLICATION}/runs").decode().splitlines()
    pointer = decode(raw_pointer)
    exact_schema("#CyberPointer", pointer)
    run_id = pointer["run_id"]
    if not runs or run_id != max(runs):
        raise ValueError("Cyber pointer does not select the newest retained run")
    seals = retained_git("log", "--diff-filter=A", "--format=%H", revision, "--",
                         f"{PUBLICATION}/runs/{run_id}/manifest.json").decode().splitlines()
    if len(seals) != 1 or raw_pointer != retained_file(seals[0], pointer_path):
        raise ValueError("Cyber pointer differs from its original seal")
    bundles = []
    for expected in sorted(runs, reverse=True):
        if run_id != expected:
            raise ValueError("Cyber predecessor chain omits a retained run")
        bundle = verified_bundle(revision, run_id)
        if run_id == pointer["run_id"] and pointer["authority_revision"] != bundle["manifest"]["authority_revision"]:
            raise ValueError("Cyber pointer authority differs from its manifest")
        bundles.append(bundle)
        run_id = bundle["evidence"]["previous_run"]
    if run_id is not None:
        raise ValueError("Cyber predecessor is outside the retained inventory")
    yield from bundles


def project_daily(target, requested):
    for bundle in sealed_bundles():
        if bundle["manifest"]["run_id"] == requested:
            candidate = {"target": target, **bundle}
            exported = cue_export("#CyberDaily", candidate)
            if any(exported[k] != v for k, v in candidate.items()):
                raise ValueError("incomplete Cyber publication")
            return exported["run"]
    raise ValueError("Cyber run is outside the sealed publication chain")
