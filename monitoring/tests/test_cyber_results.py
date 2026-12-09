from copy import deepcopy
from hashlib import sha1
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from monitoring.results import cyber, cyber_weekly
from monitoring.results import project as p
from monitoring.results.review import collections
from monitoring.results.storage import publish

RUN = "20261127T153805Z"
TARGET = "canadian-surveillance"


class CyberResults(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.native = cyber.verified_bundle("HEAD", RUN)
        cls.normalized = p.project(TARGET, RUN)

    def test_sealed_history(self):
        for target, counts in (("global-cyber-incidents", [3, 7, 2]), (TARGET, [8, 0, 3])):
            for run_id, count in zip(("20261125T105956Z", "20261125T113151Z", RUN), counts, strict=True):
                with self.subTest(target=target, run_id=run_id):
                    run = p.project(target, run_id)
                    p.check_run(run)
                    self.assertEqual(len(run["results"]), count)
                    self.assertIn("checkedAt", run)
                    self.assertNotIn("generatedAt", run)
                    self.assertTrue(run["gaps"])

    def test_native_attribution(self):
        for row in self.normalized["results"]:
            source_item = self.native["evidence"]["items"][row["cyber"]["item"]]
            fact = source_item["facts"][int(row["itemID"].split("/")[-1])]
            self.assertEqual(row["cyber"]["fact"], fact)
            self.assertEqual(row["cyber"]["jurisdiction"], source_item["jurisdiction"])
            self.assertEqual(len(row["cyber"]["channels"]), len(fact["citations"]))
            self.assertNotIn("acquiredAt", row["source"])
            self.assertNotIn("observedAt", row)
            self.assertEqual(row["evidence"][0]["uri"], self.native["evidenceURI"])

    def test_time_substitution(self):
        for path in (("generatedAt",), ("results", 0, "observedAt"), ("results", 0, "source", "acquiredAt")):
            run = deepcopy(self.normalized)
            parent = run
            for part in path[:-1]:
                parent = parent[part]
            parent[path[-1]] = run["checkedAt"]
            with self.subTest(path=path), self.assertRaises(subprocess.CalledProcessError):
                p.check_run(run)

    def test_daily_cannot_be_weekly(self):
        run = deepcopy(self.normalized)
        run["taskID"] = "projects.cyber-incidents.ttp-review"
        with self.assertRaises(subprocess.CalledProcessError):
            p.check_run(run)

    def test_immutable_outputs_and_desk(self):
        with TemporaryDirectory() as root:
            publish(Path(root), TARGET, RUN)
            raw = (Path(root) / TARGET / (RUN + ".json")).read_bytes()
            self.assertEqual(raw, p.encode(p.project(TARGET, RUN)))
            pack = collections([p.decode(raw)])
            self.assertNotIn("date", pack["sections"]["Records"][0])
            self.assertIn(self.normalized["checkedAt"], str(pack["sections"]["Runs"]))
            run = deepcopy(self.normalized)
            run["results"][0]["cyber"]["jurisdiction"] = "altered"
            with self.assertRaises(ValueError):
                collections([run])

    def test_reference_time(self):
        bundle = deepcopy(self.native)
        bundle["evidence"]["checkedAt"] = "2026-12-01T00:00:00Z"
        with self.assertRaises(subprocess.CalledProcessError):
            p.cue_export("#CyberDaily", {"target": TARGET, **bundle})

    def test_precision_and_event_consistency(self):
        bundle = deepcopy(self.native)
        bundle["evidence"]["checkedAt"] = "2026-11-27T15:38:05.001Z"
        self.assertEqual(p.cue_export("#CyberDaily", {"target": TARGET, **bundle})["run"]["checkedAt"],
                         "2026-11-27T15:38:05.001Z")
        fact = next(v for v in bundle["evidence"]["items"].values() if v["stream"] == TARGET)["facts"][0]
        fact["eventDate"] = "2026-11-25"
        fact["eventAt"] = "2026-11-24T23:59:00Z"
        p.cue_export("#CyberDaily", {"target": TARGET, **bundle})
        fact["eventAt"] = "2026-11-20T00:00:00Z"
        with self.assertRaises(subprocess.CalledProcessError):
            p.cue_export("#CyberDaily", {"target": TARGET, **bundle})
        del fact["eventAt"]
        fact["citations"][0]["sourceDate"] = "2038-01-01"
        with self.assertRaises(subprocess.CalledProcessError):
            p.cue_export("#CyberDaily", {"target": TARGET, **bundle})

    def test_rehashed_report(self):
        original = cyber.retained_file
        body = b"substitute report"
        digest = sha1(f"blob {len(body)}\0".encode() + body).hexdigest()
        def substituted(*args):
            raw = original(*args)
            if args[-1].endswith("report.md"):
                return body
            if args[-1].endswith("/manifest.json"):
                manifest = p.decode(raw)
                manifest["artifacts"][0]["gitBlobSHA"] = digest
                return p.encode(manifest)
            return raw
        with patch.object(cyber, "retained_file", substituted), self.assertRaisesRegex(ValueError, "projection differs"):
            cyber.verified_bundle("HEAD", RUN)

    def test_revision_before_authority(self):
        with self.assertRaisesRegex(ValueError, "registered authority"):
            cyber.declared_sources("1d00217f6bc6bbfecbfe4faf7b8b5a2fc6190cec", {}, {}, {})

    def test_latest_pointer_rollback(self):
        original = cyber.retained_file
        previous = cyber.retained_git("log", "--format=%H", "--", cyber.PUBLICATION + "/latest.json").decode().splitlines()[1]
        tip = cyber.retained_git("rev-parse", "HEAD").decode().strip()

        def rolled_back(revision, path):
            if revision == tip and path == cyber.PUBLICATION + "/latest.json":
                return original(previous, path)
            return original(revision, path)

        with patch.object(cyber, "retained_file", rolled_back), self.assertRaisesRegex(ValueError, "newest retained"):
            list(cyber.sealed_bundles())

    def test_rollback_followed_by_publication(self):
        bundle = deepcopy(self.native)
        bundle["evidence"]["previous_run"] = "20261125T105956Z"
        with patch.object(cyber, "verified_bundle", return_value=bundle), self.assertRaisesRegex(ValueError, "omits"):
            next(cyber.sealed_bundles())

    def test_prior_pointer(self):
        original = cyber.retained_file
        def stale(*args):
            raw = original(*args)
            if args[0].endswith("^") and args[-1].endswith("latest.json"):
                return original("HEAD", cyber.PUBLICATION + "/latest.json")
            return raw
        with patch.object(cyber, "retained_file", stale), self.assertRaisesRegex(ValueError, "prior publication"):
            cyber.verified_bundle("HEAD", RUN)

    def test_unregistered_channel(self):
        bundle = deepcopy(self.native)
        citation = next(iter(bundle["evidence"]["items"].values()))["facts"][0]["citations"][0]
        citation["channel"] = "invented"
        with self.assertRaises(subprocess.CalledProcessError):
            p.cue_export("#CyberDaily", {"target": TARGET, **bundle})

    def test_retained_weekly_identity(self):
        from monitoring.tests.weekly.verify import artifacts, verify
        native, qualified, identity = artifacts()
        self.assertTrue(verify(native, qualified, identity).startswith("weekly-gap/v1/2026-12-07/"))
        for i in range(3):
            changed = list(artifacts())
            changed[i] += b" "
            with self.subTest(artifact=i), self.assertRaises(ValueError):
                verify(*changed)
        original = dict(review=p.decode(native), qualification=p.decode(qualified), identity=p.decode(identity))
        for key, value in (("reviewDate", "2026-12-14"), ("normalizerRevision", "0" * 40),
                           ("taskID", self.normalized["taskID"]), ("publicationID", RUN)):
            altered = deepcopy(original)
            altered["identity"][key] = value
            with self.subTest(field=key), self.assertRaises(subprocess.CalledProcessError):
                p.cue_export("#WeeklyGapPublication", altered)
        altered = deepcopy(original)
        altered["qualification"]["gaps"] = []
        with self.assertRaises(subprocess.CalledProcessError):
            p.cue_export("#WeeklyGapPublication", altered)

    def test_weekly_fixture_independent_of_daily_publication(self):
        # A synthetic coverage-only fixture exercises the real weekly checker offline.
        review = {
            "task": "projects.cyber-incidents.ttp-review", "monday": "2026-12-07",
            "runs": [], "assessments": [],
            "sources": {source: {"status": "gap", "reason": "offline fixture"}
                        for source in ("misp", "stix")},
            "gaps": ["No sealed publication in this week. Daily coverage is unknown.",
                     "misp: offline fixture", "stix: offline fixture"],
        }
        with TemporaryDirectory() as root:
            path = Path(root) / "review.json"
            path.write_bytes(p.encode(review))
            export = cyber_weekly.qualify(path, None)
            self.assertEqual(export["records"], [])
            self.assertEqual(export["reviewDate"], "2026-12-07")
            self.assertEqual(export["sources"], review["sources"])
            self.assertNotIn("checkedAt", export)
            review["gaps"] = []
            path.write_bytes(p.encode(review))
            with self.assertRaises(subprocess.CalledProcessError):
                cyber_weekly.qualify(path, None)

    def test_weekly_gap_substitution_without_assessments(self):
        bundles = list(cyber.sealed_bundles())
        review = dict(task="projects.cyber-incidents.ttp-review", monday="2026-11-30",
                      runs=[b["manifest"]["run_id"] for b in bundles], assessments=[],
                      sources={k: {"status": "gap", "reason": "fixture"} for k in ("misp", "stix")},
                      gaps=["uncommitted replacement"])
        # The working-copy native checker returned this altered coverage-only
        # result. Independent admission still compares the complete committed gaps.
        with patch.object(cyber_weekly.subprocess, "check_output", return_value=p.encode({"review": review, "findings": []})), \
             patch.object(cyber_weekly, "sealed_bundles", return_value=iter(bundles)), \
             self.assertRaisesRegex(ValueError, "weekly coverage gaps"):
            cyber_weekly.qualify(Path("fixture.json"), None)

    def test_disputed_weekly_retains_counterevidence(self):
        ref = dict(source="example", channel="official", url="https://example.org/1",
                   record="record", revision="v1", selector="passage", sourceDate="2026-11-25")
        assessment = dict(stream="canadian-surveillance", run=RUN, item="record", fact=0, use="disputed",
                          basis="attributed-report", tactic="fixture", technique="fixture", behavior="fixture",
                          confidence="low", rationale="competing accounts", contradictions=[ref], context=[])
        review = dict(task="projects.cyber-incidents.ttp-review", monday="2026-11-30",
                      runs=[RUN], assessments=[assessment], gaps=["fixture"],
                      sources={s: {"status": "gap", "reason": "fixture"} for s in ("misp", "stix")})
        finding = dict(assessment=assessment, evidence=dict(statement="fixture", basis="attributed",
                       citations=[dict(ref, revision="v2")]), catalogReferences={}, jurisdiction="Canada",
                       sealedEvidenceURI=self.native["evidenceURI"])
        source = dict(review=review, findings=[finding])
        out = p.cue_export("#CyberWeeklyReview", source)["qualification"]["records"][0]
        self.assertEqual(out["counterevidence"], [ref])
        self.assertEqual(out["citations"][0]["revision"], "v2")
        self.assertEqual(out["assessedUse"], "disputed")
        assessment["contradictions"] = []
        with self.assertRaises(subprocess.CalledProcessError):
            p.cue_export("#CyberWeeklyReview", source)

    def test_digest_and_orphan(self):
        original = cyber.retained_file
        def altered(*args):
            raw = original(*args)
            return raw + b" " if args[-1].endswith("/evidence.json") else raw
        with patch.object(cyber, "retained_file", altered), self.assertRaisesRegex(ValueError, "digest mismatch"):
            cyber.verified_bundle("HEAD", RUN)
        with self.assertRaisesRegex(ValueError, "outside the sealed"):
            p.project(TARGET, "20261207T132937Z")


if __name__ == "__main__":
    unittest.main()
