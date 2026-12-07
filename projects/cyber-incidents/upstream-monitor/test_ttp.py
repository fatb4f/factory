"""Offline qualification for Monday review and the daily evidence boundary."""

import json
import subprocess
import unittest
from unittest.mock import patch

import publish
import ttp


class ReviewTests(unittest.TestCase):
    def setUp(self):
        self.run = "20261127T153805Z"
        self.a = dict(stream="global-major-cyber", run=self.run, item="example", fact=0,
                      use="documented", basis="observed-behavior", tactic="example",
                      technique="synthetic", behavior="fixture", confidence="medium",
                      rationale="cited disclosure", contradictions=[], context=[])
        gap = {"status": "gap", "reason": "offline"}
        self.review = dict(task="projects.cyber-incidents.ttp-review", monday="2026-11-30",
                           sources=dict(misp=gap, stix=gap), runs=[self.run],
                           gaps=["offline"], assessments=[self.a])
        self.fact = dict(basis="primary", evidenceKind="documented-behavior")
        self.item = dict(facts=[self.fact], stream=self.a["stream"], disposition="material")
        self.runs = {self.run: {"example": self.item}}

    def test_schedule(self):
        tasks = json.loads(subprocess.check_output(["cue", "export", ".", "-e", "tasks"]))
        self.assertEqual(tasks["projects.cyber-incidents.upstream-monitor"]["cadence"], {"frequency": "daily"})
        self.assertEqual(tasks[self.review["task"]]["cadence"], {"frequency": "weekly", "weekday": "monday"})
        self.assertEqual(str(ttp.window("2026-11-02")[0]), "2026-10-26")
        with self.assertRaises(ValueError):
            ttp.window("2026-11-01")

    def test_contract(self):
        publish.vet(self.review, "#WeeklyReview")
        for change in ({"use": "disputed"}, {"run": "20261128T000000Z"}, {"fact": -1},
                       {"basis": "attributed-report"}, {"attackID": "CVE-2026-0000"}):
            with self.subTest(change=change), self.assertRaises(subprocess.CalledProcessError):
                publish.vet(dict(self.review, assessments=[dict(self.a, **change)]), "#WeeklyReview")

    def test_resolve_both_streams(self):
        for stream in publish.STREAMS:
            self.item["stream"] = self.a["stream"] = stream
            self.assertEqual(ttp.resolve(self.review, self.runs, {})[0]["evidence"], self.fact)
        self.a["stream"] = "global-major-cyber"
        with self.assertRaises(ValueError):
            ttp.resolve(self.review, self.runs, {})

    def test_use_requires_evidence(self):
        for change in (dict(basis="attributed"), dict(evidenceKind="policy"),
                       dict(evidenceKind="procurement"), dict(evidenceKind=None)):
            self.item["facts"] = [dict(self.fact, **change)]
            with self.assertRaises(ValueError):
                ttp.resolve(self.review, self.runs, {})
        self.item["facts"] = [self.fact]
        self.a["attackID"] = "T1000"
        with self.assertRaises(ValueError):
            ttp.resolve(self.review, self.runs, {"misp": {"T1000": []}})

    def test_catalogs(self):
        obj = dict(type="attack-pattern", id="example", modified="revision", spec_version="2.1",
                   external_references=[dict(source_name="mitre-attack", external_id="T1000")])
        stix = dict(type="bundle", objects=[obj, dict(obj, revoked=True), dict(obj, x_mitre_deprecated=True)])
        self.assertEqual(ttp.index("stix", json.dumps(stix)), {"T1000": [["example", "revision"]]})
        misp = dict(type="mitre-attack-pattern", version=2, values=[dict(uuid="example", meta=dict(external_id="T1000"))])
        self.assertEqual(ttp.index("misp", json.dumps(misp)), {"T1000": [["example", "2"]]})
        with self.assertRaises(ValueError):
            ttp.index("stix", '{"type":"bundle","objects":[]}')
        with patch("ttp.fetch", side_effect=[b'{"sha":"invalid"}']):
            with self.assertRaises(ValueError):
                ttp.catalog("stix", dict(repo="example/repo", path="example.json"), None)


if __name__ == "__main__":
    unittest.main()
