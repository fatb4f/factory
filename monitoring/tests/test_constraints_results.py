import copy
from pathlib import Path
import subprocess
import tempfile
import unittest

from monitoring.results import project as p
from monitoring.results.review import collections
from monitoring.results.storage import publish

TARGET = "industrial-constraints"
SEPTEMBER = "20260905T171620Z"
EMPTY = "20260914T123204Z"
NOVEMBER = "20261127T153805Z"


class ConstraintsResults(unittest.TestCase):
    def setUp(self):
        path = p.ROOT / "world" / TARGET / "runs" / SEPTEMBER
        self.manifest = p.decode((path / "manifest.json").read_bytes())
        self.records = p.decode((path / "evidence.json").read_bytes())
        self.payload = {
            "target": TARGET, "artifact": {"uri": "https://example.org/manifest.json", "sha256": "a" * 64},
            "evidenceURI": "https://example.org/evidence.json",
            "bundle": {"manifest": self.manifest, "evidence": self.records},
        }

    def rejected(self):
        with self.assertRaises((ValueError, subprocess.CalledProcessError)):
            p.map_constraints(self.payload)

    def test_opaque_record_resolves_through_explicit_reference(self):
        run = p.map_constraints(self.payload)
        event = run["results"][0]
        source = event["source"]
        self.assertEqual(source["recordID"], self.records[0]["provenance"]["recordID"])
        self.assertEqual(source["family"], "institutional-web")
        self.assertEqual(source["uri"], self.records[0]["uri"])
        self.assertEqual(event["observedAt"], self.records[0]["provenance"]["observedAt"])
        self.assertEqual([e["locator"] for e in event["evidence"]], ["/4", "/0"])
        self.assertIn(self.manifest["publication"]["coverageGaps"][1]["affects"][0]["id"], run["gaps"][1])

    def test_missing_uri(self):
        del self.records[0]["uri"]
        self.rejected()

    def test_missing_document(self):
        del self.records[0]
        self.rejected()

    def test_ambiguous_evidence(self):
        second = copy.deepcopy(self.records[0])
        second["id"] += ".copy"
        self.records[4]["evidence"].append({"kind": "document", "id": second["id"]})
        self.records.append(second)
        self.rejected()

    def test_conflicting_provenance(self):
        self.records[0]["provenance"]["publisher"] = "different-publisher"
        self.rejected()

    def test_missing_acquisition(self):
        del self.records[4]["provenance"]["acquiredAt"]
        self.rejected()

    def test_run_time_cannot_substitute_for_observation(self):
        del self.records[4]["provenance"]["observedAt"]
        self.rejected()

    def test_inconsistent_run_identity(self):
        self.manifest["runID"] = NOVEMBER
        self.rejected()

    def test_unadmitted_event(self):
        self.manifest["publication"]["events"].pop()
        self.rejected()

    def test_duplicate_event(self):
        self.records.append(self.records[-1])
        self.rejected()

    def test_missing_publication_decision(self):
        del self.manifest["publication"]["decision"]
        self.rejected()

    def test_supported_claim(self):
        self.records.append({"kind": "claim", "id": "claim.unauthorized", "proposition": "constraint"})
        self.rejected()

    def test_unresolved_gap(self):
        self.manifest["publication"]["coverageGaps"][0]["affects"] = [{"kind": "document", "id": "missing"}]
        self.rejected()

    def test_impossible_calendar_date(self):
        for index in (0, 4):
            self.records[index]["provenance"]["observedAt"] = "2026-02-30"
        self.rejected()

    def test_all_historical_dispositions(self):
        with self.assertRaisesRegex(ValueError, "artifact_digest_mismatch: evidence.json"):
            p.project(TARGET, "20260907T121304Z")
        with self.assertRaises(subprocess.CalledProcessError):
            p.project(TARGET, "20260921T122705Z")
        for run_id, count in [(SEPTEMBER, 4), (EMPTY, 0), (NOVEMBER, 1)]:
            with self.subTest(run=run_id):
                run = p.project(TARGET, run_id)
                self.assertEqual((run["publication"], run["coverage"], len(run["results"])), ("admitted", "partial", count))

    def test_publication_and_review(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            publish(root, TARGET, NOVEMBER)
            publish(root, TARGET, EMPTY)
            run = p.decode((root / TARGET / (NOVEMBER + ".json")).read_bytes())
            self.assertEqual(run["results"][0]["observedAt"], "2026-11-23")
            pack = collections([run])
            self.assertEqual(pack["sections"]["Records"][0]["date"], "2026-11-23")
            self.assertEqual((root / TARGET / (NOVEMBER + ".md")).read_bytes(), p.markdown(p.project(TARGET, NOVEMBER)))
            run["results"][0]["source"]["publisher"] = "substitute"
            with self.assertRaisesRegex(ValueError, "retained source"):
                collections([run])


if __name__ == "__main__":
    unittest.main()
