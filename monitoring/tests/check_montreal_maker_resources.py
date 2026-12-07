#!/usr/bin/env python3
"""Check the local maker watch policy with normalized synthetic inputs."""

import copy
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import NamedTemporaryFile, TemporaryDirectory
import unittest

ROOT = Path(__file__).resolve().parents[2]
LEAF = ROOT / "monitoring/montreal-maker-resources"
AS_OF = 1796587200  # 2026-12-06 15:00 in Montréal
PROVIDERS = json.loads(subprocess.check_output(
    ["cue", "export", f"./{LEAF.relative_to(ROOT)}", "-e", "watch"],
    cwd=ROOT,
))["providers"]


def event(**overrides):
    return {
        "provider": "lespacemaker", "localID": "intro-tour",
        "title": "Intro tour", "venue": "Workshop",
        "evidence": {
            "url": "https://example.org/organizer-event",
            "authority": "organizer", "checkedAt": AS_OF,
        },
        "kind": "occurrence", "activity": "tour", "status": "scheduled",
        "startsAt": AS_OF + 3600, "admission": "registration",
        "cost": "free", "fingerprint": "a" * 64, **overrides,
    }


def evaluate(findings=(), baseline=None, *, coverage=None):
    run = {
        "asOf": AS_OF,
        "baseline": baseline,
        "coverage": coverage if coverage is not None else {
            key: {"status": "complete"} for key in PROVIDERS
        },
        "findings": list(findings),
    }
    # CUE computes findings' canonical IDs and the delivery decision.
    with NamedTemporaryFile(mode="w", dir=LEAF, suffix=".cue") as node:
        node.write("package montrealmakerresources\nrun: #Run & " + json.dumps(run))
        node.flush()
        result = subprocess.run(
            ["cue", "export", str(LEAF / "contract.cue"), str(LEAF / "sources.cue"),
             node.name, "-e", "run"], cwd=ROOT, capture_output=True, text=True,
        )
    return json.loads(result.stdout) if not result.returncode else result.stderr


class LockedEnvironment(unittest.TestCase):
    def test_actual_project_syncs_offline_with_committed_lock(self):
        with TemporaryDirectory(prefix="montreal-packaging-") as scratch:
            root = Path(scratch)
            env = {key: value for key, value in os.environ.items()
                   if not key.startswith("UV_") and key not in {"VIRTUAL_ENV", "CONDA_PREFIX"}}
            env.update(UV_CACHE_DIR=str(root / "cache"),
                       UV_PROJECT_ENVIRONMENT=str(root / "venv"),
                       XDG_CONFIG_HOME=str(root / "config"),
                       XDG_CONFIG_DIRS=str(root / "system-config"))

            def uv(directory, *args):
                return subprocess.run(
                    ["uv", *args, "--offline", "--no-python-downloads", "--python", sys.executable],
                    cwd=directory, env=env, capture_output=True, text=True,
                )

            for args in (("lock", "--check"), ("sync", "--locked")):
                result = uv(LEAF, *args)
                self.assertEqual(result.returncode, 0, result.stderr)
            self.assertTrue((root / "venv" / "pyvenv.cfg").is_file())

            missing = root / "missing-lock"
            missing.mkdir()
            shutil.copyfile(LEAF / "pyproject.toml", missing / "pyproject.toml")
            result = uv(missing, "lock", "--check")
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("uv.lock", result.stderr)
            self.assertFalse((missing / "uv.lock").exists())


class WatchPolicy(unittest.TestCase):
    def test_complete_first_baseline_is_manual(self):
        self.assertEqual(evaluate([event()])["decision"], "baseline")

    def test_new_tour_and_market_are_distinct(self):
        market = event(localID="winter-market", activity="maker-market")
        run = evaluate([event(), market], {})
        self.assertEqual(run["decision"], "notify")
        self.assertEqual({item["id"] for item in run["changes"]}, {
            "lespacemaker/intro-tour", "lespacemaker/winter-market",
        })

    def test_same_occurrence_cannot_be_counted_twice(self):
        self.assertIn("_uniqueFindings", evaluate([event(), event()], {}))

    def test_expired_event_deadline_and_outside_horizon_are_quiet(self):
        for item in (
            event(startsAt=AS_OF - 60),
            event(registrationDeadline=AS_OF - 60),
            event(startsAt=AS_OF + 22 * 86400),
        ):
            with self.subTest(item=item):
                self.assertEqual(evaluate([item], {})["decision"], "quiet")

    def test_timestamp_and_url_refresh_is_quiet(self):
        old = event()
        amended = copy.deepcopy(old)
        amended["evidence"].update(url="https://example.org/repost", checkedAt=AS_OF - 60)
        self.assertEqual(evaluate([amended], {"lespacemaker/intro-tour": old})["decision"], "quiet")

    def test_cancellation_and_reschedule_of_known_event_notify(self):
        old = event()
        for item in (
            event(status="cancelled", fingerprint="b" * 64),
            event(startsAt=AS_OF + 7200, fingerprint="b" * 64),
            event(startsAt=AS_OF + 22 * 86400, fingerprint="b" * 64),
        ):
            with self.subTest(item=item):
                run = evaluate([item], {"lespacemaker/intro-tour": old})
                self.assertEqual(run["changes"], [{"id": "lespacemaker/intro-tour", "type": "changed"}])

    def test_changed_membership_fee_does_not_require_event_date(self):
        old = event(kind="venue-access", localID="membership")
        for field in ("activity", "startsAt", "status"):
            old.pop(field)
        new = dict(old, priceCAD=75, fingerprint="b" * 64)
        run = evaluate([new], {"lespacemaker/membership": old})
        self.assertEqual(run["changes"], [{"id": "lespacemaker/membership", "type": "changed"}])

    def test_baseline_cannot_alias_another_occurrence(self):
        self.assertIn("_baselineIDs", evaluate([event()], {"lespacemaker/other": event()}))

    def test_future_baseline_evidence_cannot_trigger_change(self):
        future = event()
        future["evidence"]["checkedAt"] = AS_OF + 1
        result = evaluate([event(fingerprint="b" * 64)], {"lespacemaker/intro-tour": future})
        self.assertIsInstance(result, str)
        self.assertIn("_baselineEvidence", result)

    def test_first_seen_cancellation_does_not_alert(self):
        self.assertEqual(evaluate([event(status="cancelled")], {})["decision"], "quiet")

    def test_missing_listing_is_not_cancellation(self):
        self.assertEqual(evaluate([], {"lespacemaker/intro-tour": event()})["decision"], "quiet")

    def test_partial_coverage_is_not_quiet(self):
        coverage = {key: {"status": "complete"} for key in PROVIDERS}
        coverage["foulab"] = {"status": "blocked", "reason": "Site unavailable"}
        run = evaluate([], {}, coverage=coverage)
        self.assertEqual(run["coverageGaps"], ["foulab"])
        self.assertEqual(run["decision"], "coverage-gap")
        run = evaluate([event()], {}, coverage=coverage)
        self.assertEqual(run["coverageGaps"], ["foulab"])
        self.assertEqual(run["decision"], "notify")

    def test_coverage_cannot_omit_a_seed(self):
        coverage = {key: {"status": "complete"} for key in PROVIDERS if key != "foulab"}
        self.assertRegex(evaluate([], {}, coverage=coverage),
                         r"coverage\.foulab|coverageGaps: unresolved disjunction")


if __name__ == "__main__":
    unittest.main()
