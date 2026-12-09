"""Invented acquisition examples. No medical interpretation."""
import copy
import json
import subprocess
import tempfile
import unittest
from decimal import Decimal
from pathlib import Path

import ivac_regulatory as regulatory
import ivac_transitions as transitions
import ivac_workbench as workbench


class TransitionTests(unittest.TestCase):
    def setUp(self):
        root = regulatory.ROOT / 'personal/ivac/workbench'
        self.base = json.loads((root / 'synthetic-workbench.json').read_text(), parse_float=Decimal)
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.note = Path(tmp.name) / 'note'
        text = 'Invented dispensing record for compound Z.'
        self.note.write_text(text)
        paths = {'clinical': root / 'synthetic.txt', 'internal': root / 'synthetic.txt',
                 'note': self.note}
        self.bindings = dict(evidence_paths=paths, anchor_text_paths=paths,
                             corpus_paths={'synthetic-2021': (root.parent / 'regulatory/fixtures/synthetic.txt',) * 2})
        sha = regulatory.digest(self.note.read_bytes())
        anchor = dict(id='note', evidence={'id': 'note'}, artifactDigest=sha, textDigest=sha,
                      page=1, start=0, end=len(text), exactText=text, transcription='machine-unreviewed')
        common = dict(episodeID='change', attributedTo=None, quantity=None, instructions=None,
                      eventTime=None, reportTime=dict(value='spring', precision='approximate'),
                      conflicts=[], explanations=[], anchorID=None, missingSource='unavailable', source='recall')
        self.link = dict(format='ivac.transition-supplement/v1', previousDigest=transitions.digest(self.base),
                         snapshot=dict(id='after', previousSnapshotID='initial', stage='supplement',
                                       caseID=self.base['caseID'], ordinal=1, recordedAt='2026-02-01T00:00:00Z'),
                         semanticAdmission='none', reviewGaps=['awaiting review'], anchors={'note': anchor},
                         reports=[dict(common, id='supply', kind='dispensing', source='dispensing-record',
                                       description=text, anchorID='note', missingSource=None),
                                  dict(common, id='impact', kind='functional-impact', attributedTo='observer',
                                       description='Paused rehearsal', explanations=['noise', 'fatigue']),
                                  dict(common, id='other', kind='functional-impact', source='clinician-document',
                                       description='No pause recorded', conflicts=['impact'])])

    def test_roundtrip_and_second_append(self):
        for kind in ['prescription', 'administration', 'exposure', 'symptom', 'onset']:
            self.link['reports'].append(dict(self.link['reports'][1], id=kind, kind=kind,
                                             description='Invented ' + kind))
        del self.link["reports"][0]["conflicts"]
        del self.link["reports"][0]["explanations"]
        before = copy.deepcopy(self.base)
        history, rows = transitions.append(self.base, [], self.link, bindings=self.bindings)
        self.assertEqual(before, self.base)
        self.assertEqual([json.loads(r['reportJSON']) for r in rows], self.link['reports'])
        onset = json.loads(rows[-1]['reportJSON'])
        self.assertIsNone(onset['eventTime'])
        self.assertEqual(onset['reportTime']['precision'], 'approximate')
        self.assertTrue(all(r['semanticAdmission'] == 'none' for r in rows))
        second = copy.deepcopy(self.link)
        second['snapshot'].update(id='later', previousSnapshotID='after', ordinal=2)
        second.update(previousDigest=transitions.digest(history[0]), anchors={},
                      reports=[dict(second['reports'][1], id='later-report', kind='symptom')])
        both, _ = transitions.append(self.base, history, second, bindings=self.bindings)
        self.assertEqual(history, [self.link])
        self.assertEqual(both, [self.link, second])
        history[0]['reviewGaps'].append('tamper')
        with self.assertRaises(ValueError):
            transitions.append(self.base, history, second, bindings=self.bindings)

    def test_no_implicit_authority(self):
        for change in [dict(kind='administration'), dict(instructions='daily'), dict(kind='onset'),
                       dict(diagnosis='asserted'), dict(causation=True), dict(permanence=True),
                       dict(legalQualification=True), dict(anchorID='absent'), dict(conflicts=['supply']),
                       dict(id='impact'), dict(missingSource='inconsistent')]:
            with self.subTest(change=change), self.assertRaises(subprocess.CalledProcessError):
                link = copy.deepcopy(self.link)
                link['reports'][0].update(change)
                workbench.cue_validate(link, '#TransitionSupplement')

    def test_missing_provenance_and_lineage(self):
        for change in [dict(missingSource=None), dict(conflicts=['missing']),
                       dict(eventTime=dict(value='invented', precision='unknown'))]:
            with self.subTest(change=change), self.assertRaises(subprocess.CalledProcessError):
                link = copy.deepcopy(self.link)
                link['reports'][1].update(change)
                workbench.cue_validate(link, '#TransitionSupplement')
        for change in [dict(caseID='wrong'), dict(previousSnapshotID='wrong'), dict(ordinal=3)]:
            with self.subTest(change=change), self.assertRaisesRegex(ValueError, 'lineage'):
                link = copy.deepcopy(self.link)
                link['snapshot'].update(change)
                transitions.append(self.base, [], link, bindings=self.bindings)

    def test_integrity(self):
        self.note.write_text('changed')
        with self.assertRaisesRegex(ValueError, 'digest mismatch'):
            transitions.append(self.base, [], self.link, bindings=self.bindings)


if __name__ == '__main__':
    unittest.main()
