"""Synthetic fixtures only. All case relationships are candidates."""
import subprocess
import unittest
from ivac_longitudinal import _compute, validate_input, verified


def example():
    anchor = dict(documentID='doc', elementID='leaf')
    leaf = dict(locator='page 1', digest='a'*64, extraction='text')
    doc = dict(kind='assessment', locator='synthetic', digest='b'*64,
               representation='projection', elements={'leaf': leaf})
    finding = dict(period='unknown', statement='example', basis='history',
                   limits='unconfirmed', anchors=[anchor])
    slot = dict(findingID='plan', service='example', zone='Etc/UTC',
                start='2020-01-01T09:00:00Z', end='2020-01-01T10:00:00Z',
                status='scheduled', attendance='unknown')
    return dict(version='ivac.longitudinal/v1', baseline='c'*64, documents={'doc': doc},
                findings={'obs': finding, 'other': dict(finding, basis='derived'),
                          'plan': dict(finding, basis='schedule')},
                chains={'test':['step']}, appointments={'slot': slot}, activities={}, adjudication='not-determined',
                transitions={'step':dict(prior='obs', subsequent='other', interpretation='hypothesis',
                                         alternatives=['other cause'], test='retrieve source')},
                questions={'q':dict(evidence=['obs'], contrary=['other'], gaps=['needs review'],
                                    targets=[dict(annex='I', elementID='1', state='candidate',
                                                  rationale='example')])})


class IndexTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.corpus = verified()[0].model_dump(mode='json', exclude_unset=True)

    def test_paths(self):
        x = example()
        rid = str(next(b for b in self.corpus['blocks'] if b['ratings'])['ratings'][0]['citation']['start'])
        x['questions']['q']['targets'].append(dict(annex='II',elementID=rid,
                                                    state='candidate',rationale='separate review'))
        validate_input(x)
        result = _compute(x,self.corpus)
        p = result['paths']
        self.assertEqual([len(result['catalog'][k]) for k in ['I','II']], [48,319])
        self.assertEqual(p['byDocument']['doc']['leaf']['obs']['q']['II'][rid], 'evidence')
        self.assertTrue(p['byAnnex']['I']['1']['q']['contrary']['other'])
        self.assertEqual(p['byFinding']['obs']['successors']['step'],'other')
        self.assertNotIn('targets',p['byFinding']['plan'])

    def test_reject(self):
        for path, value in [
            ('findings.obs.anchors.0.elementID','absent'),
            ('questions.q.targets.0.annex','II'),
            ('chains.test',['missing']),
            ('chains.test',['step','step']),
            ('questions.q.targets.0.focus',dict(block='missing', passage='1',mark='0')),
            ('questions.q.contrary',['obs']),
            ('appointments.slot.attendance','attended'),
            ('appointments.slot.end','2020-01-01T08:00:00Z'),
            ('transitions.step.interpretation','caused'),
            ('transitions.step.subsequent','absent'),
            ('questions.q.targets.0.state','established'),
            ('documents.doc.elements.leaf.extraction','unreadable')]:
            with self.subTest(path=path):
                x = example()
                obj = x
                *keys,k = path.split('.')
                for key in keys:
                    obj = obj[int(key) if key.isdigit() else key]
                obj[k] = value
                with self.assertRaises(subprocess.CalledProcessError):
                    _compute(x,self.corpus)


if __name__ == '__main__':
    unittest.main()
