from copy import deepcopy
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import unittest

from monitoring.results import project as p
from monitoring.results.industrial_audit import audit
from monitoring.results.review import collections
from monitoring.results.storage import publish

TARGET = "industrial-signals"
RUN = "20261127T153805Z"


class IndustrialSignals(unittest.TestCase):
    def setUp(self):
        self.manifest, self.artifact, _, _ = p.retained_manifest(TARGET, RUN)
        self.event = self.manifest["events"][0]
        self.attempt = self.manifest["acquisition"][0]

    def project(self):
        return p.cue_export("#IndustrialSignals", {
            "manifest": self.manifest, "target": TARGET, "artifact": self.artifact
        })["run"]

    def reject(self):
        with self.assertRaises(subprocess.CalledProcessError):
            self.project()

    def test_history(self):
        rows = {r["runID"]: r for r in audit("HEAD")}
        for run_id in ("20260907T121301Z", "20260914T123201Z"):
            self.assertIn("missing-acquisition-attempts", rows[run_id]["reasons"])
            self.assertIn("missing-source-uri", rows[run_id]["reasons"])
        self.assertEqual(rows["20260921T122702Z"]["reasons"], ["invalid-native-manifest"])
        self.assertEqual(rows[RUN]["status"], "admitted")

    def test_real_publication_and_review(self):
        with TemporaryDirectory() as root:
            publish(Path(root), TARGET, RUN)
            raw = (Path(root) / TARGET / (RUN + ".json")).read_bytes()
            data = p.decode(raw)
            self.assertEqual(p.encode(p.project(TARGET, RUN)), raw)
            self.assertEqual(data["results"][0]["observedAt"], "2026-11-23")
            self.assertEqual(data["results"][0]["industrialDetail"], self.event["detail"])
            self.assertEqual(data["industrial"]["acquisition"], [self.attempt])
            self.assertEqual(data["industrial"]["coverageGaps"][0]["followThroughStage"], "expenditure")
            self.assertIn("funding-award", str(collections([data])))
            data["results"][0]["observedAt"] = data["generatedAt"]
            with self.assertRaises(ValueError):
                collections([data])

    def test_typed_details(self):
        for detail in (
            {"kind": "funding-flow", "flowKind": "disbursement", "basis": "funder-record"},
            {"kind": "funding-flow", "flowKind": "audited-expenditure", "basis": "audited-report"},
            {"kind": "project-milestone", "milestoneKind": "construction-started", "state": "started"},
            {"kind": "outcome", "direction": "unknown", "dimension": "capacity"},
        ):
            self.event["detail"] = detail
            self.assertEqual(self.project()["results"][0]["industrialDetail"], detail)

    def test_conflicting_publishers_for_one_revision(self):
        other = deepcopy(self.event)
        other["id"] += "-other"
        other["provenance"]["publisher"] = "Conflicting publisher"
        self.manifest["events"].append(other)
        self.reject()

    def test_acquisition_time_conflict(self):
        self.attempt["acquiredAt"] = "2026-11-26T15:38:05Z"
        self.reject()

    def test_acquisition_unlinked(self):
        del self.attempt["recordID"]
        self.reject()

    def test_ambiguous_acquisition(self):
        self.manifest["acquisition"].append(deepcopy(self.attempt))
        self.reject()

    def test_invalid_day(self):
        self.event["provenance"]["observedAt"] = "2026-11-31"
        self.reject()

    def test_missing_observation_time(self):
        del self.event["provenance"]["observedAt"]
        self.reject()

    def test_discovery_only(self):
        self.event["provenance"].update(source="gdelt", channel="events")
        self.attempt.update(source="gdelt", channel="events", mode="bigquery")
        self.reject()

    def test_blocked_discovery(self):
        self.manifest.update(events=[], outcome="source_gap")
        self.attempt.update(source="gdelt", channel="events", mode="bigquery", outcome="source-unavailable")
        self.manifest["coverageGaps"][0].update(source="gdelt",channel="events", gapKind="source-unavailable")
        data = self.project()
        self.assertEqual(data["coverage"], "blocked")
        self.assertEqual(data["industrial"]["providers"], {"gdelt": "google-bigquery"})
        self.assertEqual(data["results"], [])

    def test_unsupported_claim(self):
        self.event["detail"]["causedBy"] = "prior-signal"
        self.reject()

    def test_channel_detail(self):
        self.event["provenance"].update(source="google-bigquery", channel="google-patents")
        self.attempt.update(source="google-bigquery", channel="google-patents", mode="bigquery")
        self.reject()

    def test_future_acquisition(self):
        self.event["provenance"]["acquiredAt"] = self.attempt["acquiredAt"] = "2028-01-01T00:00:00Z"
        self.reject()

    def test_future_observation(self):
        self.event["provenance"]["observedAt"] = "2026-12-01"
        self.reject()
        self.event["provenance"]["observedAt"] = "2026-11-27T18:00:00+01:00"
        self.reject()
        self.event["provenance"]["observedAt"] = "2026-11-27T16:38:05+01:00"
        self.assertEqual(self.project()["coverage"], "partial")

    def test_failed_acquisition_gap(self):
        self.manifest["acquisition"].append(dict(self.attempt, source="gdelt", channel="events",
            mode="bigquery", outcome="source-unavailable"))
        self.reject()

    def test_contradictory_gap(self):
        self.manifest["acquisition"].append(dict(self.attempt, outcome="expected-follow-through-unavailable",
            gapKind="follow-through-missing", followThroughStage="disbursement"))
        self.reject()

    def test_channel_not_registered(self):
        self.event["provenance"]["channel"] = "invented"
        self.attempt["channel"] = "invented"
        self.reject()

    def test_empty_run(self):
        self.manifest.update(events=[], outcome="no_material_events", coverageGaps=[])
        self.assertEqual(self.project()["coverage"], "complete")

    def test_published_results_artifact_integrity(self):
        from hashlib import sha256
        target_dir = p.STORE / TARGET
        index = p.decode((target_dir / "index.json").read_bytes())
        self.assertIn(RUN, index["runs"])
        raw_json = (target_dir / f"{RUN}.json").read_bytes()
        raw_md = (target_dir / f"{RUN}.md").read_bytes()
        self.assertEqual(sha256(raw_json).hexdigest(), index["runs"][RUN]["json"])
        self.assertEqual(sha256(raw_md).hexdigest(), index["runs"][RUN]["md"])
        self.assertEqual(raw_json, p.encode(p.project(TARGET, RUN)))
        self.assertGreater(len(p.decode(raw_json)["results"]), 0)


if __name__ == "__main__":
    unittest.main()
