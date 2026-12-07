#!/usr/bin/env python3
"""Regression checks for full-profile validation at the public loader boundary."""

import copy
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

import ivac_review_profile as adapter


ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / 'personal/ivac/workbench/synthetic-review-profile.json'


class ReviewProfileTests(unittest.TestCase):
    def setUp(self):
        self.value = json.loads(FIXTURE.read_text(encoding='utf-8'))

    def source_id(self, role):
        return next(key for key, source in self.value['sources'].items() if source['role'] == role)

    def observation_from(self, source_id):
        return next(key for key, observation in self.value['observations'].items()
                    if observation['sourceID'] == source_id)

    def test_unavailable_source_can_only_be_listed_as_a_gap(self):
        source_id = self.source_id('supporting-archive')
        source = dict(self.value['sources'][source_id], availability='unavailable')
        self.value['sources']['missing-log'] = source
        with self.assertRaises(subprocess.CalledProcessError):
            adapter.validate_profile(self.value)
        source['availabilityReason'] = 'The invented log was never retained.'
        adapter.validate_profile(self.value)
        self.value['observations']['missing-entry'] = dict(
            self.value['observations'][self.observation_from(source_id)], sourceID='missing-log'
        )
        with self.assertRaises(subprocess.CalledProcessError):
            adapter.validate_profile(self.value)

    def test_cli_round_trip_and_omitted_fields(self):
        for source in self.value['sources'].values():
            source.pop('date', None)
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'source with spaces.json'
            path.write_text(json.dumps(self.value), encoding='utf-8')
            result = subprocess.run(
                [sys.executable, str(ROOT / 'scripts/ivac_review_profile.py'),
                 'validate', str(path), '--json'],
                cwd=directory, check=True, capture_output=True, text=True,
            )
        self.assertEqual(json.loads(result.stdout), self.value)

    def test_trace_resolves_steps_and_only_reachable_evidence(self):
        loop_id, loop = next(iter(self.value['loops'].items()))
        edge = self.value['edges'][loop['edgeIDs'][0]]
        edge['observableTest'] = 'Compare two controlled practice runs.'
        edge['reviewQuestion'] = 'Does changing the labels alter the result?'
        profile = adapter.validate_profile(self.value)
        trace = adapter.trace_loop(profile, loop_id)

        self.assertEqual(trace['challenge'], loop['challenge'])
        self.assertEqual(trace['snapshot'], self.value['snapshot'])
        self.assertEqual([step['edgeID'] for step in trace['steps']], loop['edgeIDs'])
        cited = set()
        for step in trace['steps']:
            original = self.value['edges'][step['edgeID']]
            for key in ('status', 'polarity', 'alternatives', 'observableTest', 'reviewQuestion', 'gaps'):
                self.assertEqual(step.get(key), original.get(key))
            for key in ('observationIDs', 'contraryIDs'):
                self.assertEqual(step[key], original[key])
                cited.update(step[key])
            for endpoint in ('from', 'to'):
                key = original[endpoint]
                self.assertEqual(step[endpoint], {'id': key, **self.value['claims'][key]})
                cited.update(step[endpoint]['supportIDs'])
                cited.update(step[endpoint]['contraryIDs'])

        self.assertEqual(set(trace['observations']), cited)
        self.assertLess(len(cited), len(self.value['observations']))
        for key in cited:
            observation = self.value['observations'][key]
            source = self.value['sources'][observation['sourceID']]
            self.assertEqual(trace['observations'][key], {**observation, 'source': source})

    def test_trace_preserves_omitted_optional_lists(self):
        loop_id, loop = next(iter(self.value['loops'].items()))
        edge = self.value['edges'][loop['edgeIDs'][0]]
        edge.pop('contraryIDs')
        claim = self.value['claims'][edge['from']]
        claim.pop('contraryIDs')
        claim.pop('gaps')
        profile = adapter.validate_profile(self.value)
        self.assertEqual(profile.model_dump(mode='json', by_alias=True, exclude_unset=True), self.value)
        step = adapter.trace_loop(profile, loop_id)['steps'][0]
        self.assertNotIn('contraryIDs', step)
        self.assertNotIn('contraryIDs', step['from'])
        self.assertNotIn('gaps', step['from'])
        self.assertEqual(step['from']['supportIDs'], claim['supportIDs'])

        edge['contraryIDs'] = None
        with self.assertRaises(subprocess.CalledProcessError):
            adapter.validate_profile(self.value)

    def test_trace_cli_and_unknown_id(self):
        loop_id = next(iter(self.value['loops']))
        command = [sys.executable, str(ROOT / 'scripts/ivac_review_profile.py'), 'trace', str(FIXTURE)]
        trace = subprocess.run(command + [loop_id], check=True, capture_output=True, text=True)
        self.assertEqual(json.loads(trace.stdout), adapter.trace_loop(adapter.load_profile(FIXTURE), loop_id))
        missing = subprocess.run(command + ['missing-loop'], capture_output=True, text=True)
        self.assertNotEqual(missing.returncode, 0)
        self.assertEqual(missing.stdout, '')
        self.assertEqual(missing.stderr.strip(), "unknown loop ID: 'missing-loop'")

    def test_duplicate_json_keys(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'duplicate.json'
            path.write_text('{"sources": {}, "sources": {}}', encoding='utf-8')
            with self.assertRaisesRegex(ValueError, 'duplicate JSON key'):
                adapter.load_profile(path)

    def test_open_cycle_with_individually_valid_edges(self):
        edge_ids = next(iter(self.value['loops'].values()))['edgeIDs']
        edge = self.value['edges'][edge_ids[0]]
        self.value['claims']['unused-endpoint'] = copy.deepcopy(self.value['claims'][edge['to']])
        edge['to'] = 'unused-endpoint'
        with self.assertRaises(subprocess.CalledProcessError):
            adapter.validate_profile(self.value)

    def test_unresolved_observation(self):
        claim = next(iter(self.value['claims'].values()))
        claim['contraryIDs'] = ['missing-observation']
        with self.assertRaises(subprocess.CalledProcessError):
            adapter.validate_profile(self.value)

    def test_group_evidence_alone_cannot_establish_an_individual_need(self):
        source = self.source_id('daily-support-literature')
        self.value['observations']['published-example'] = {
            'sourceID': source, 'anchor': 'Table 1', 'statement': 'A group finding.',
            'basis': 'published-group-evidence', 'period': 'Study period',
        }
        self.value['claims']['support-example'] = {
            'kind': 'support-need', 'statement': 'A proposed individual need.',
            'supportIDs': ['published-example'], 'contraryIDs': [], 'gaps': [],
        }
        with self.assertRaises(subprocess.CalledProcessError):
            adapter.validate_profile(self.value)

    def test_a_workplace_comparator_cannot_supply_the_lapvic_criterion(self):
        source = self.source_id('cnesst-apipp')
        self.value['observations']['comparison-example'] = {
            'sourceID': source, 'anchor': 'Example item', 'statement': 'An external criterion.',
            'basis': 'legal-text', 'period': 'Example edition',
        }
        self.value['claims']['legal-example'] = {
            'kind': 'legal-criterion', 'statement': 'A proposed governing criterion.',
            'supportIDs': ['comparison-example'], 'contraryIDs': [], 'gaps': [],
        }
        with self.assertRaises(subprocess.CalledProcessError):
            adapter.validate_profile(self.value)

    def test_registering_a_role_without_observations_is_insufficient(self):
        daily_support = self.source_id('daily-support-literature')
        for observation in self.value['observations'].values():
            if observation['sourceID'] == daily_support:
                observation['sourceID'] = self.source_id('scientific-literature')
        with self.assertRaises(subprocess.CalledProcessError):
            adapter.validate_profile(self.value)

    def test_both_decision_layers_must_be_cited_in_decision_reasons(self):
        for missing, replacement in [('internal-opinion', 'formal-decision'),
                                     ('formal-decision', 'internal-opinion')]:
            with self.subTest(missing=missing):
                value = copy.deepcopy(self.value)
                sources = {kind: {key for key, src in value['sources'].items() if src['kind'] == kind}
                           for kind in (missing, replacement)}
                replacement_obs = next(key for key, obs in value['observations'].items()
                                       if obs['sourceID'] in sources[replacement])
                for claim in value['claims'].values():
                    if claim['kind'] == 'decision-reason':
                        claim['supportIDs'] = [
                            replacement_obs if value['observations'][key]['sourceID'] in sources[missing]
                            else key for key in claim['supportIDs']
                        ]
                with self.assertRaises(subprocess.CalledProcessError):
                    adapter.validate_profile(value)

    def test_procedural_form_alone_cannot_supply_a_governing_criterion(self):
        for source in self.value['sources'].values():
            if source['role'] == 'lapvic-law':
                source['kind'] = 'procedure-form'
        with self.assertRaises(subprocess.CalledProcessError):
            adapter.validate_profile(self.value)

    def test_administrative_legal_and_comparison_claims_are_not_causal_endpoints(self):
        for kind in ('decision-reason', 'legal-criterion', 'comparator'):
            claim = next(key for key, item in self.value['claims'].items() if item['kind'] == kind)
            for endpoint in ('from', 'to'):
                with self.subTest(kind=kind, endpoint=endpoint):
                    value = copy.deepcopy(self.value)
                    edge = copy.deepcopy(next(iter(value['edges'].values())))
                    edge[endpoint] = claim
                    value['edges']['external-edge'] = edge
                    with self.assertRaises(subprocess.CalledProcessError):
                        adapter.validate_profile(value)

    def test_a_group_study_alone_cannot_support_an_individual_edge(self):
        observation = self.observation_from(self.source_id('scientific-literature'))
        next(iter(self.value['edges'].values()))['observationIDs'] = [observation]
        with self.assertRaises(subprocess.CalledProcessError):
            adapter.validate_profile(self.value)


if __name__ == '__main__':
    unittest.main()
