"""Offline projection tests. Only temporary fixtures are published."""

from contextlib import chdir
from copy import deepcopy
import json
from pathlib import Path
import subprocess
import tempfile
import unittest

import publish
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from monitoring.defensive import watch as weekly


def candidate():
    schedule = weekly.acquire_schedule()
    results = {key: {"registration": record, "status": "coverage_gap", "reason": "fixture"}
               for key, record in schedule["landscapes"].items()}
    for key in weekly.export(".", "securityStandards"):
        record = schedule["landscapes"][key]
        results[key] = {
            "registration": record, "status": "baseline",
            "snapshot": {
                "schemaVersion": "1.0.0", "id": key, "name": record["title"],
                "observedAt": "2026-11-30T09:00:00Z", "scope": [key],
                "projects": [{"id": key, "name": record["title"], "developments": []}],
                "monitoring": {"status": "registered",
                               "reference": f"monitoring/oss-landscapes/{key}/registration.json"},
            },
            "observations": [
                {"source": source, "channel": channel, "status": "resolved", "evidence": [source],
                 **({"version": "fixture-1"} if channel == "releases" and key != "nist" else {})}
                for source in record["sources"] for channel in ("releases", "pending", "advisories")
            ],
        }
    return {"schedule": schedule, "run_id": "20261130T090000Z", "terminal_state": "coverage_gap",
            "authority_revision": subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip(),
            "results": results}


class WeeklyTests(unittest.TestCase):
    def test_dst_window(self):
        self.assertEqual(weekly.previous_week("20260309T120000Z")[1],
                         ("20260302T050000Z", "20260309T040000Z"))

    def test_projection(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "candidate.json"
            run = candidate()
            path.write_bytes(publish.encode(run))
            result = weekly.report(path)
            self.assertEqual(result["standards"]["mitre"]["releases"][0]["version"], "fixture-1")
            self.assertIsNone(result["standards"]["nist"]["releases"][0]["version"])
            self.assertEqual(result["cyber"]["startInclusive"], "20261123T050000Z")
            self.assertEqual(result["cyber"]["endExclusive"], "20261130T050000Z")
            self.assertEqual(result["cyber"]["coverage"], "coverage_gap")
            for stream in publish.STREAMS:
                self.assertGreater(result["cyber"]["streams"][stream]["distinctItems"], 0)
            self.assertEqual(result["stack"]["id"], "python-centric")
            run["authority_revision"] = "a" * 40
            path.write_bytes(publish.encode(run))
            with self.assertRaises(ValueError):
                weekly.report(path)
            del run["results"]["mitre"]
            path.write_bytes(publish.encode(run))
            with self.assertRaises(subprocess.CalledProcessError):
                weekly.report(path)

    def test_version_identity_and_minimization(self):
        evidence = publish.read_json(publish.WATCH / "runs/20261127T153805Z/evidence.json")
        key, item = next(iter(evidence["items"].items()))
        fact = item["facts"][0]
        ref = fact["citations"][0]
        fact["citations"] = [ref, deepcopy(ref), {**ref, "revision": "another revision"}]
        item["facts"] = [fact]
        evidence["items"] = {key: item}
        report = weekly.aggregate([evidence])
        bucket = report["streams"][item["stream"]]
        self.assertEqual(bucket["distinctCitations"], 2)
        self.assertEqual(bucket["distinctItems"], 1)
        for private in (item["title"], fact["statement"], ref["url"], ref["selector"]):
            self.assertNotIn(private, json.dumps(report))
        self.assertEqual(weekly.aggregate([])["coverage"], "no_publications")

    def test_seals_window_and_lineage(self):
        # Build two real publications in an isolated tree using the owning publisher.
        with tempfile.TemporaryDirectory() as tmp, chdir(tmp):
            for name in ("contracts", "cue.mod", "projects/cyber-incidents/.agents"):
                path = Path(name)
                path.parent.mkdir(parents=True, exist_ok=True)
                path.symlink_to(weekly.ROOT / path, target_is_directory=True)
            first, end = "20261123T050000Z", "20261130T050000Z"
            for previous, run in ((None, first), (first, end)):
                evidence = publish.read_json(weekly.ROOT / publish.WATCH / "runs/20261127T153805Z/evidence.json")
                evidence.update(previous_run=previous, run_id=run,
                                checkedAt=f"2026-11-{run[6:8]}T05:00:00Z")
                path = Path("input.json")
                path.write_bytes(publish.encode(evidence))
                publish.execute(path, False)
            self.assertEqual([r["run_id"] for r in weekly.ttp.sealed_runs("2026-11-30")], [first])
            items, gaps = weekly.ttp.observations("2026-11-30")
            self.assertEqual(list(items), [first])
            self.assertTrue(gaps)
            (publish.WATCH / "runs" / first / "summary.md").write_text("altered")
            with self.assertRaisesRegex(ValueError, "sealed"):
                list(weekly.ttp.sealed_runs("2026-11-30"))


if __name__ == "__main__":
    unittest.main()
