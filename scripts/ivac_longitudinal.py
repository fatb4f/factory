"""Project a private, version-pinned index. No fuzzy or clinical joins."""
from datetime import datetime
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import tempfile
from zoneinfo import ZoneInfo

from ivac_workbench import PACKAGE, regulatory
from ivac_annex_corpus import verified
from ivac_review_profile import _unique_object
from personal.ivac.workbench.generated.longitudinal import LongitudinalTransport


def validate_input(data):
    model = LongitudinalTransport.model_validate(data)
    if model.model_dump(mode='json', exclude_unset=True, by_alias=True) != data:
        raise ValueError('lossy longitudinal transport')
    for slot in data['appointments'].values():
        zone = ZoneInfo(slot['zone'])
        start, end = (datetime.fromisoformat(slot[k]) for k in ('start', 'end'))
        if any(t.tzinfo is None or t.utcoffset() != t.astimezone(zone).utcoffset()
               for t in (start, end)) or end <= start:
            raise ValueError('invalid appointment interval or offset')
    return model


def _compute(data, corpus):
    # Evaluate the full conjunction before selecting any projection.
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / 'bundle.json'
        path.write_text(json.dumps({'lattice': {'input': data, 'corpus': corpus}}))
        def run(*args):
            return subprocess.run(['cue', *args], cwd=regulatory.ROOT,
                                  capture_output=True, check=True).stdout
        run('vet', '-c', PACKAGE, str(path), '-d', '{lattice: #LongitudinalLattice}')
        return json.loads(run('export', PACKAGE, str(path), '-e',
                              '{paths: lattice.paths, catalog: lattice.catalog}'))


def verify_sources(data, baseline, blobs):
    """Verify content identity without imposing a consumer-specific baseline format."""
    validate_input(data)
    if sha256(baseline).hexdigest() != data['baseline']:
        raise ValueError('baseline mismatch')
    for doc in data['documents'].values():
        for record in [doc, *doc['elements'].values()]:
            key = record['digest']
            if key not in blobs or sha256(blobs[key]).hexdigest() != key:
                raise ValueError('missing or changed blob')


def project(data, baseline, blobs):
    """Require explicit bytes keyed by hash. Never open an input-provided path."""
    verify_sources(data, baseline, blobs)
    pack = json.loads(baseline, object_pairs_hook=_unique_object)
    if pack.get('format') != 'review-desk/1':
        raise ValueError('unknown snapshot')
    corpus = pack['annexCorpus']
    verified(corpus)
    return _compute(data, corpus)
