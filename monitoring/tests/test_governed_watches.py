"""Exercise the PR gate against temporary Git history and the native CUE contracts."""

import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from monitoring.governance import pending, watches


class GovernedWatches(unittest.TestCase):
    def git(self, *args):
        return subprocess.check_output(
            ["git", "-c", "user.name=Fixture", "-c", "user.email=test@example.invalid",
             "-c", "commit.gpgSign=false", *args], cwd=self.root,
        )

    def commit(self):
        self.git("add", ".")
        self.git("commit", "-qm", "fixture", "--allow-empty")
        return self.git("rev-parse", "HEAD").decode().strip()

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.git("init", "-q", "-b", "main")
        self.base = self.commit()
        self.run_id = "20310106T120000Z"
        self.manifest = self.root / "world/engineering-signals/runs" / self.run_id / "manifest.json"
        self.manifest.parent.mkdir(parents=True)
        self.manifest.write_text(json.dumps({
            "runID": self.run_id, "generatedAt": "2031-01-06T12:00:00Z",
            "outcome": "no_material_events", "events": [], "coverageGaps": [],
        }))
        # Only Git reads use the fixture. Exercise the checked-out CUE authority.
        self.enterContext(patch.object(watches.results, "retained_git", self.git))

    def test_merge_and_unrelated_changes(self):
        self.git("switch", "-qc", "task")
        head = self.commit()
        self.git("switch", "-q", "main")
        (self.root / "unrelated").touch()
        base = self.commit()
        self.assertEqual(watches.check(self.base, base), 0)
        with self.assertRaisesRegex(ValueError, "check out"):
            watches.check(base, head)
        self.git("merge", "-q", "--no-ff", "-m", "test merge", head)
        self.manifest.write_text("dirty checkout")
        self.assertEqual(watches.check(base, head), 1)

    def test_opaque_record_does_not_require_downstream_url(self):
        data = json.loads(self.manifest.read_text())
        data.update(outcome="events_observed", events=[{
            "id": "synthetic", "kind": "engineering-event", "signalKind": "test-result",
            "surface": "materials", "headline": "Fixture", "maturity": "prototype",
            "disposition": "track", "provenance": {
                "source": "fixture", "channel": "lab", "recordID": "opaque:123",
                "revision": "1", "acquiredAt": data["generatedAt"],
            },
        }])
        self.manifest.write_text(json.dumps(data))
        head = self.commit()
        self.assertEqual(watches.check(self.base, head), 1)
        self.assertEqual(self.git("status", "--porcelain"), b"")

    def test_invalid_manifest(self):
        self.manifest.write_text(json.dumps({"runID": self.run_id, "unknown": True}))
        with self.assertRaises(subprocess.CalledProcessError):
            watches.check(self.base, self.commit())

    def test_retained_bundle_is_immutable(self):
        base = self.commit()
        (self.manifest.parent / "extra").touch()
        with self.assertRaisesRegex(ValueError, "already exists"):
            watches.check(base, self.commit())
        self.manifest.unlink()
        with self.assertRaisesRegex(ValueError, "already exists"):
            watches.check(base, self.commit())

    def test_two_branches_add_the_same_run(self):
        self.git("switch", "-qc", "task")
        head = self.commit()
        self.git("switch", "-q", "main")
        self.manifest.parent.mkdir(parents=True)
        self.manifest.write_text("concurrent submission")
        base = self.commit()
        self.git("switch", "-q", "task")
        with self.assertRaisesRegex(ValueError, "already exists"):
            watches.check(base, head)

    def test_ledger_retry_and_regression(self):
        task = "world.engineering-signals.monitor"
        path = self.root / pending.LEDGERS / (task + ".json")
        path.parent.mkdir(parents=True)
        def write(stamp):
            path.write_text(json.dumps(dict(task_id=task, last_run_at=stamp, outcome="source_gap")))
            return self.commit()
        with patch.object(pending, "retained_git", self.git):
            base = write("2031-01-06T08:15:00-05:00")
            pending.check_ledger_progress(base, write("2031-01-06T13:30:00Z"))
            with self.assertRaisesRegex(ValueError, "rewind"):
                pending.check_ledger_progress(base, write("2031-01-06T13:10:00Z"))
            for change in [{}, {"outcome": " "}, {"outcome": "quiet", "seeded_from": "cutover"}]:
                path.write_text(json.dumps(dict(task_id=task, last_run_at="2031-01-06T14:00:00Z", **change)))
                with self.assertRaises(subprocess.CalledProcessError):
                    pending.check_ledger_progress(base, self.commit())
            path.unlink()
            with self.assertRaisesRegex(ValueError, "missing"):
                pending.check_ledger_progress(base, self.commit())

    def test_sealed_bundle_inventory(self):
        target = "industrial-constraints"
        run_id = "20261127T153805Z"
        directory = f"world/{target}/runs/{run_id}"
        # Replay an existing immutable fixture, then introduce an unsealed file.
        self.manifest.unlink()
        shutil.copytree(watches.results.ROOT / directory, self.root / directory)
        (self.root / directory / "extra").touch()
        with self.assertRaisesRegex(ValueError, "bundle artifact"):
            watches.check(self.base, self.commit())

    def test_event_and_explicit_refs(self):
        event = self.root / "event.json"
        event.write_text(json.dumps({"pull_request": {
            "base": {"sha": self.base}, "head": {"sha": "--help"},
        }}))
        with patch.dict(os.environ, GITHUB_EVENT_NAME="pull_request", GITHUB_EVENT_PATH=str(event)):
            with self.assertRaises(ValueError):
                watches.revisions(None, None)
        with self.assertRaises(ValueError):
            watches.revisions(self.base, None)
        self.assertEqual(watches.revisions(self.base, self.base), (self.base, self.base))
