"""One public Gazette unit and an invented exchange. No case material."""
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import tempfile
import unittest

import ivac_timeline as timeline
from ivac_annex_corpus import verified
from ivac_longitudinal import verify_sources
from ivac_workbench import PACKAGE, cue_validate, regulatory
from test_ivac_activity_assessment import sample
from test_ivac_timeline import fixture, package


def example():
    exchange, files, pages = fixture()
    first = exchange['timeline'][0]['evidence'][0]
    second = dict(first, start=first['end'] + 1, quote='Synthetic assessment beta.')
    second['end'] = second['start'] + len(second['quote'])
    exchange['timeline'][0]['evidence'].append(second)
    with tempfile.TemporaryDirectory() as directory:
        path = package(Path(directory) / 'input.zip', exchange, files, pages)
        baseline = path.read_bytes()
        receipt = timeline.ingest(path, Path(directory) / 'timeline.duckdb')
        source = timeline.VerifiedPackage(path)
        try:
            rows = timeline.project(source)
            acquisition = dict(format='ivac.timeline-acquisition/v1', dataset_id=source.dataset_id,
                               exchange=source.exchange, pages=source.page_index,
                               payloads=source.payload_index, semantic_admission='none')
        finally:
            source.close()

    corpus = verified()[0].model_dump(mode='json', exclude_unset=True)
    block = next(b for b in corpus['blocks'] if b['annex'] == 'I' and '1' in b['owners'])
    passage, mark = next((p, i) for p in block['passages'] for i, m in enumerate(p['marks'])
                         if m['kind'] == 'severity' and 'severityNumber' in m)
    focus = dict(block=block['id'], passage=str(passage['citation']['start']), mark=str(mark))
    index, assessment = sample()
    index['questions']['q']['targets'][0]['focus'] = focus
    index['baseline'] = assessment['baseline'] = sha256(baseline).hexdigest()
    doc = index['documents'].pop('doc')
    leaf = doc['elements'].pop('leaf')
    source_id = exchange['sources'][0]['id']
    index['documents'][source_id] = doc
    raw = files['raw/source.txt']
    doc.update(digest=sha256(raw).hexdigest(), representation='original')
    blobs = {doc['digest']: raw}
    reviews = {}
    events = [a for a in rows['evidence_anchors'] if a['owner_kind'] == 'event']
    for a, fid in zip(events, ['obs', 'other'], strict=True):
        key = a['anchor_id']
        data = a['quote'].encode()
        digest = sha256(data).hexdigest()
        blobs[digest] = data
        doc['elements'][key] = dict(leaf, digest=digest)
        index['findings'][fid]['anchors'] = [dict(documentID=source_id, elementID=key)]
        route = dict(questionID='q', findingID=fid, severity=focus,
                     criterion=dict(block=focus['block'], passage=focus['passage']),
                     rationale='Synthetic review question only')
        reviews[key] = dict(disposition='linked', routes=[route])
    for fid in ['plan', 'note']:
        index['findings'][fid]['anchors'] = index['findings']['other']['anchors']
    remaining = [a for a in rows['evidence_anchors'] if a['owner_kind'] != 'event']
    for a, state in zip(remaining, ['unresolved', 'unrelated', 'inaccessible'], strict=True):
        reviews[a['anchor_id']] = dict(disposition=state, reason='Synthetic coverage example')
    verify_sources(index, baseline, blobs)
    counts = {k: receipt['tables'][k] for k in ('events', 'evidence_anchors', 'assessment_comparisons')}
    return dict(unit='1', acquisition=acquisition, anchors=rows['evidence_anchors'],
                receipt=dict(dataset_id=receipt['dataset_id'], **counts),
                comparisons=rows['assessment_comparisons'], reviews=reviews,
                assessment=dict(index=dict(input=index, corpus=corpus), input=assessment))


def project(value):
    cue_validate(value, '#AnnexITimelineReview')
    with tempfile.TemporaryDirectory() as directory:
        path = Path(directory) / 'review.json'
        path.write_text(regulatory.exact_json({'annexTimeline': value}))
        return json.loads(subprocess.check_output(
            ['cue', 'export', PACKAGE, str(path), '-e', 'annexTimeline.projection'],
            cwd=regulatory.ROOT))


class AnnexTimelineTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.value = example()

    def test_paths_and_coverage(self):
        result = project(self.value)
        self.assertEqual(result['coverage'], dict(
            events=2, eventsWithoutEvidence=['event-earlier'], anchors=5,
            linked=2, unrelated=1, unresolved=1, inaccessible=1,
            upstreamCoverage={'semantics': 'not-admitted'}, upstreamGaps=['Synthetic input only']))
        self.assertEqual(result['adjudication'], 'not-determined')
        for role, fid in [('evidence', 'obs'), ('contrary', 'other')]:
            target = self.value['assessment']['index']['input']['questions']['q']['targets'][0]
            focus = target['focus']
            severity = result['byUnit']['1'][focus['block']][focus['passage']][focus['mark']]
            routes = severity[focus['block']][focus['passage']]['q'][role][fid]
            self.assertEqual(len(routes), 1)
            anchor, keys = next(iter(routes.items()))
            record = result['byAnchor'][anchor]
            self.assertIn(anchor, result['byEvent']['event-later']['anchorIDs'])
            self.assertEqual(record['ownerID'], 'event-later')
            self.assertEqual(record['date'], '2020-02-01')
            route = record['routes'][next(iter(keys))]
            self.assertEqual((route['findingID'], route['evidenceRole']), (fid, role))
            self.assertEqual(route['transitions']['step']['interpretation'], 'hypothesis')
            self.assertEqual(route['state'], 'candidate')
            activity = next(iter(route['activities'].values()))
            self.assertEqual(activity['activity']['findingID'], fid)
            self.assertEqual(activity['assessment']['taskID'], 'task')
            if role == 'evidence':
                self.assertEqual(activity['assessment']['supports'][0]['status'], 'received')
        self.assertEqual(len(result['byAnchor']), 5)
        self.assertEqual(result['byEvent']['event-earlier']['anchorIDs'], [])

    def test_empty_links_preserve_the_denominator(self):
        value = deepcopy(self.value)
        for key in value['reviews']:
            value['reviews'][key] = dict(disposition='unresolved', reason='Awaiting review')
        result = project(value)
        self.assertEqual(result['coverage']['unresolved'], 5)
        self.assertEqual(result['byUnit'], {'1': {}})
        self.assertTrue(all('routes' not in a for a in result['byAnchor'].values()))

    def test_rejections(self):
        anchor = self.value['anchors'][0]['anchor_id']
        for field, replacement in [
            (('unit',), 'missing'),
            (('unit',), '2'),
            (('receipt', 'evidence_anchors'), 4),
            (('anchors', 0, 'dataset_id'), 'sha256:' + '0' * 64),
            (('anchors', 0, 'owner_id'), 'missing'),
            (('anchors', 0, 'integrity'), 'locator-only'),
            (('anchors', 0, 'text_sha256'), 'sha256:' + '0' * 64),
            (('anchors', 0, 'start'), 1),
            (('anchors', 1, 'anchor_id'), anchor),
            (('reviews', 'absent'), dict(disposition='unrelated', reason='extra')),
            (('reviews', anchor, 'routes', 0, 'findingID'), 'other'),
            (('reviews', anchor, 'routes', 0, 'severity', 'mark'), '999'),
            (('reviews', anchor, 'routes', 0, 'criterion', 'passage'), 'missing'),
            (('reviews', anchor, 'routes', 0, 'role'), 'contrary'),
            (('reviews', anchor), None),
        ]:
            with self.subTest(field=field, replacement=replacement):
                value = deepcopy(self.value)
                obj = value
                for key in field[:-1]:
                    obj = obj[key]
                if replacement is None:
                    del obj[field[-1]]
                else:
                    obj[field[-1]] = replacement
                with self.assertRaises(subprocess.CalledProcessError):
                    cue_validate(value, '#AnnexITimelineReview')


if __name__ == '__main__':
    unittest.main()
