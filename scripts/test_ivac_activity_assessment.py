"""Synthetic assessment fixtures. CUE checks the joins beyond transport validation."""
from hashlib import sha256
import subprocess
import unittest

from ivac_activity_assessment import _compute, project, validate_input
from ivac_annex_corpus import verified
from test_ivac_longitudinal import example


def sample():
    index = example()
    activity = dict(domain='example', task='sort cards', function='limitation',
                    degree='unknown', frequency='unknown', help='unknown')
    index['activities'] = {
        'a': dict(activity, findingID='obs'),
        'b': dict(activity, findingID='other', function='preserved'),
    }
    index['findings']['obs']['period'] = '2020'
    index['findings']['other']['period'] = '2021'
    index['findings']['note'] = dict(index['findings']['other'], statement='instructions changed')
    support = dict(provider='other', action='reminder', status='received', detail='repeat the rule')
    frequency = dict(window='one week', outcome='assisted', count=1, opportunities=2)
    comparison = dict(earlier='a', later='b', question='Same setting?',
                      alternatives=['different instructions'], status='requires-review')
    assessment = dict(
        version='ivac.activity-assessment/v1', baseline=index['baseline'],
        tasks={'task': dict(title='Sort cards', exampleIDs=['manualGrips'],
                            related={'note': 'context'}, prompts=['observe'], gaps=['unknown'])},
        observations={
            'a': dict(taskID='task', performance='with-support', supports=[support],
                      measures=[], frequency=frequency),
            'b': dict(taskID='task', performance='unknown', supports=[], measures=[]),
        },
        comparisons={'change': comparison}, adjudication='not-determined')
    return index, assessment


class AssessmentTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.corpus = verified()[0].model_dump(mode='json', exclude_unset=True)

    def test_round_trip_and_evidence_roles(self):
        index, assessment = sample()
        validate_input(assessment)
        result = _compute(index, self.corpus, assessment)
        paths = result['paths']
        task = paths['byTask']['task']
        self.assertEqual(task['comparisons'], assessment['comparisons'])
        self.assertEqual(task['examples'], {'manualGrips': 'grips'})
        self.assertTrue(paths['byExample']['manualGrips']['task'])
        self.assertEqual(paths['byFinding']['note']['relatedTasks']['task'], 'context')
        self.assertEqual(task['related'], {'note': 'context'})
        self.assertEqual(set(paths['byAnnex']['I']), {'1'})
        self.assertEqual(result['records']['b']['assessment'], assessment['observations']['b'])
        self.assertEqual(task['observations'], {'a': 'obs', 'b': 'other'})
        for finding, role in [('obs', 'evidence'), ('other', 'contrary')]:
            reverse = paths['byFinding'][finding]
            self.assertTrue(reverse['tasks']['task'])
            self.assertEqual(reverse['questions']['q'], role)
            self.assertEqual(paths['byDocument']['doc']['leaf'][finding]['q']['I']['1'], role)
        self.assertNotIn('tasks', paths['byFinding']['plan'])

    def test_native_baseline_and_blob_verification(self):
        index, assessment = sample()
        baseline = b"synthetic upstream manifest"
        index['baseline'] = assessment['baseline'] = sha256(baseline).hexdigest()
        doc = index['documents']['doc']
        blobs = {}
        for record, content in [(doc, b"sample document"), (doc['elements']['leaf'], b"sample")]:
            record['digest'] = sha256(content).hexdigest()
            blobs[record['digest']] = content
        result = project(index, baseline, blobs, assessment)
        self.assertEqual(result['baseline'], assessment['baseline'])
        self.assertEqual(result['adjudication'], 'not-determined')
        with self.assertRaisesRegex(ValueError, 'baseline mismatch'):
            project(index, b"other", blobs, assessment)
        blobs[doc['digest']] = b"changed"
        with self.assertRaisesRegex(ValueError, 'missing or changed blob'):
            project(index, baseline, blobs, assessment)

    def test_task_cannot_cite_its_own_observation_as_contrary(self):
        index, assessment = sample()
        assessment['tasks']['task']['related'] = {'obs': 'contrary'}
        with self.assertRaises(subprocess.CalledProcessError) as rejected:
            _compute(index, self.corpus, assessment)
        self.assertIn(b'distinctFromObservation', rejected.exception.stderr)

        assessment['tasks']['task']['related'] = {'note': 'contrary'}
        result = _compute(index, self.corpus, assessment)
        self.assertEqual(result['paths']['byFinding']['note']['relatedTasks']['task'], 'contrary')

    def test_comparison_identity_is_independent_of_map_key(self):
        index, assessment = sample()
        comparisons = assessment['comparisons']
        comparisons['copy'] = dict(comparisons['change'])
        with self.assertRaises(subprocess.CalledProcessError) as rejected:
            _compute(index, self.corpus, assessment)
        self.assertIn(b'_uniqueComparisons', rejected.exception.stderr)

        comparisons['copy']['question'] = 'Did the instructions change?'
        result = _compute(index, self.corpus, assessment)
        self.assertEqual(result['paths']['byTask']['task']['comparisons'], comparisons)

    def test_unrelated_tasks_cannot_be_compared(self):
        index, assessment = sample()
        assessment['tasks']['new'] = dict(title='Other', exampleIDs=[], prompts=['observe'], gaps=[])
        assessment['observations']['b']['taskID'] = 'new'
        with self.assertRaises(subprocess.CalledProcessError):
            _compute(index, self.corpus, assessment)

    def test_reject(self):
        index, assessment = sample()
        proposed = dict(assessment['observations']['a']['supports'][0], status='recommended')
        for path, value in [
            ('index.activities.extra', index['activities']['a']),
            ('assessment.observations.extra', assessment['observations']['b']),
            ('assessment.baseline', 'd' * 64),
            ('assessment.observations.a.taskID', 'missing'),
            ('assessment.tasks.task.exampleIDs', ['missing']),
            ('assessment.tasks.task.exampleIDs', ['manualGrips', 'manualGrips']),
            ('assessment.tasks.task.related', {'plan': 'context'}),
            ('assessment.tasks.task.related', {'missing': 'contrary'}),
            ('index.activities.a.findingID', 'plan'),
            ('index.findings.obs.basis', 'research'),
            ('assessment.tasks.unused', dict(title='Other', exampleIDs=[], prompts=['test'], gaps=[])),
            ('assessment.observations.a.frequency.count', 3),
            ('assessment.observations.a.performance', 'independent'),
            ('assessment.observations.a.supports', []),
            ('assessment.observations.a.supports', [proposed]),
            ('assessment.observations.b.measures', [
                dict(metric='test', unit='percentile', value=101, qualifier='exact', context='sample')]),
            ('assessment.comparisons.change.later', 'a'),
            ('assessment.comparisons.change.later', 'absent'),
            ('assessment.comparisons.change.earlier', 'absent'),
            ('index.activities.b.findingID', 'obs'),
            ('assessment.adjudication', 'awarded'),
        ]:
            with self.subTest(path=path, value=value):
                index, assessment = sample()
                target = {'index': index, 'assessment': assessment}
                *keys, field = path.split('.')
                for key in keys:
                    target = target[key]
                target[field] = value
                with self.assertRaises(subprocess.CalledProcessError):
                    _compute(index, self.corpus, assessment)


if __name__ == '__main__':
    unittest.main()
