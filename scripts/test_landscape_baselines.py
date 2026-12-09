import unittest
from unittest.mock import patch

import landscape_baselines as reader


class ScopeHistory(unittest.TestCase):
    def test_scope_lineage(self):
        prior = {}
        def record(run, status, sources, **fields):
            reader.advance(prior, {'run_id': run, 'results': {'a': {
                'registration': {'sources': sources}, 'status': status, **fields}}})
        record('A', 'baseline', ['one', 'two'])
        record('B', 'coverage_gap', ['two', 'one'])
        self.assertEqual(prior['a']['run'], 'A')
        with self.assertRaisesRegex(ValueError, 'wrong scope baseline'):
            record('C', 'changed', ['two', 'one'], baselineRun='B')
        record('C', 'changed', ['two', 'one'], baselineRun='A')
        record('D', 'coverage_gap', ['another'])
        self.assertNotIn('a', prior)
        record('E', 'baseline', ['another'])
        with self.assertRaisesRegex(ValueError, 'repeated baseline'):
            record('F', 'baseline', ['another'])

    def test_historical_seal_and_byte_tamper(self):
        commit = reader.git('log', '--reverse', '--format=%H', '--', reader.POINTER).decode().split()[0]
        evidence = reader.verify(commit, 'HEAD')
        self.assertEqual(len(evidence['schedule']['landscapes']), len(evidence['results']))
        read = reader.read
        def tampered(tree, path):
            raw = read(tree, path)
            return raw + b' ' if path.endswith('/evidence.json') else raw
        with patch.object(reader, 'read', tampered), self.assertRaisesRegex(ValueError, 'artifact differs'):
            reader.verify(commit, 'HEAD')


if __name__ == '__main__':
    unittest.main()
