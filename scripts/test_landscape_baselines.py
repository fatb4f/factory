import json
from pathlib import Path
import subprocess
import tempfile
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

    def test_merged_intermediate_publication_and_orphan(self):
        with tempfile.TemporaryDirectory() as temp, patch.object(reader, 'ROOT', Path(temp)):
            root = Path(temp)
            def git(*args):
                subprocess.run(['git', '-c', 'user.name=Fixture', '-c', 'user.email=fixture@example.org',
                                *args], cwd=root, check=True, capture_output=True)
            git('init', '-q', '-b', 'main')
            git('commit', '--allow-empty', '-qm', 'start')
            git('switch', '-qc', 'acquisition')
            def record(run, move):
                bundle = root / reader.STORE / 'runs' / run
                bundle.mkdir(parents=True)
                (bundle / 'manifest.json').write_text('{}')
                if move:
                    (root / reader.POINTER).write_text(json.dumps({'run_id': run}))
                git('add', '.')
                git('commit', '-qm', run)
            record('20261101T000000Z', True)
            record('20261102T000000Z', True)
            git('switch', '-q', 'main')
            git('merge', '--no-ff', '-qm', 'integrate', 'acquisition')
            self.assertEqual(len(reader.publications('HEAD')), 2)
            git('switch', '-qc', 'rollback')
            git('checkout', 'acquisition~1', '--', reader.POINTER)
            git('commit', '-qm', 'rollback')
            record('20261103T000000Z', True)
            with self.assertRaisesRegex(ValueError, 'rolled back'):
                reader.publications('HEAD')
            git('switch', '-q', 'main')
            git('switch', '-qc', 'changed-before-pointer')
            record('20261103T000000Z', False)
            directory = root / reader.STORE / 'runs/20261103T000000Z'
            (directory / 'report.md').write_text('late replacement')
            (root / reader.POINTER).write_text(json.dumps({'run_id': '20261103T000000Z'}))
            git('add', '.')
            git('commit', '-qm', 'advance pointer with altered bundle')
            with self.assertRaisesRegex(ValueError, 'historical bundle changed'):
                reader.verify('HEAD', 'HEAD')
            git('rm', str(directory / 'report.md'))
            git('commit', '-qm', 'restore original bundle')
            with self.assertRaisesRegex(ValueError, 'historical bundle changed'):
                reader.verify('HEAD', 'HEAD')
            git('switch', '-q', 'main')
            record('20261103T000000Z', False)
            with self.assertRaisesRegex(ValueError, 'inventory differs'):
                reader.publications('HEAD')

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
