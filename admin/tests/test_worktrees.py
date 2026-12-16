"""Exercise the real local Git adapter against disposable repositories only."""

import argparse
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from factory_admin import worktrees

TOPIC = "feat/123-example"
PRUNE = ("prune", "--topic", TOPIC, "--kind", "integration", "--apply")


class WorktreeTests(unittest.TestCase):
    def git(self, *args: str, cwd: Path | None = None) -> str:
        return subprocess.check_output(
            ["git", "-C", str(cwd or self.repo), *args], text=True, stderr=subprocess.PIPE,
        ).strip()

    def cli(self, *args: str) -> dict:
        parsed = self.parser.parse_args(["worktrees", *args])
        return parsed.handler(parsed)

    def setUp(self):
        base = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.enterContext(patch.dict(os.environ, {
            **{k: v for k, v in os.environ.items() if not k.startswith("GIT_")},
            "FACTORY_WORKTREE_ROOT": str(base / "test trees"),
            "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1",
        }, clear=True))
        self.repo = base / "repo"
        self.repo.mkdir()
        self.git("init", "-b", "main")
        self.git("config", "user.name", "fixture")
        self.git("config", "user.email", "fixture@example.invalid")
        for name in (*worktrees.SPARSE_PATHS, "excluded"):
            directory = self.repo / name
            directory.mkdir(parents=True, exist_ok=True)
            (directory / "tracked").write_text("seed")
        (self.repo / ".gitignore").write_text("ignored\nadmin/.agents/transcripts/\n")
        self.git("add", ".")
        self.git("commit", "-m", "seed")
        self.git("update-ref", worktrees.MAIN, "HEAD")
        self.parser = argparse.ArgumentParser()
        self.parser.set_defaults(root=self.repo)
        worktrees.register(self.parser.add_subparsers())
        self.main = Path(self.cli("main", "--apply")["path"])

    def integration(self) -> Path:
        return Path(self.cli("integration", "--topic", TOPIC, "--apply")["path"])

    def test_lifecycle(self):
        self.assertFalse((self.main / "excluded").exists())
        self.assertEqual(self.git("branch", "--show-current", cwd=self.main), "")
        plan = self.cli("integration", "--topic", TOPIC)
        self.assertFalse(Path(plan["path"]).exists())
        task = self.integration()
        (task / "admin/tracked").write_text("changed")
        self.git("commit", "-am", "change", cwd=task)
        pin = self.git("rev-parse", TOPIC)
        test = Path(self.cli("test", "--topic", TOPIC, "--pin", pin, "--apply")["path"])
        self.assertEqual(self.git("rev-parse", "HEAD", cwd=test), pin)
        self.assertEqual(self.git("branch", "--show-current", cwd=test), "")
        with self.assertRaises(RuntimeError):
            self.cli(*PRUNE)
        self.git("update-ref", worktrees.MAIN, pin)
        self.assertTrue(any(entry["stale"] for entry in self.cli()["worktrees"]))
        with self.assertRaisesRegex(ValueError, "reconcile"):
            self.cli(*PRUNE)
        transcript = self.main / "admin/.agents/transcripts/day/raw"
        transcript.parent.mkdir(parents=True)
        transcript.write_text("preserve")
        self.cli("reconcile", "--apply")
        self.assertEqual(transcript.read_text(), "preserve")
        self.assertEqual(self.git("rev-parse", "HEAD", cwd=self.main), pin)
        self.cli(*PRUNE[:-1])
        self.assertTrue(task.exists())
        self.cli("prune", "--topic", TOPIC, "--kind", "test", "--apply")
        self.cli(*PRUNE)
        self.assertFalse(task.exists() or test.exists())
        self.assertTrue(self.main.is_dir())
        self.assertEqual(self.git("rev-parse", TOPIC), pin)
        self.assertEqual(self.git("status", "--porcelain"), "")

    def test_unpreserved_files(self):
        task = self.integration()
        for name in ("untracked", "ignored", "admin/tracked"):
            with self.subTest(name=name):
                f = task / name
                f.write_text("preserve me")
                with self.assertRaisesRegex(ValueError, "unpreserved"):
                    self.cli(*PRUNE)
                self.assertEqual(f.read_text(), "preserve me")
                f.unlink()
        (task / "admin/tracked").write_text("staged")
        self.git("add", "admin/tracked", cwd=task)
        with self.assertRaisesRegex(ValueError, "unpreserved"):
            self.cli(*PRUNE)
        self.git("restore", "--staged", "admin/tracked", cwd=task)
        self.git("update-index", "--assume-unchanged", "admin/tracked", cwd=task)
        with self.assertRaisesRegex(ValueError, "unpreserved"):
            self.cli(*PRUNE)

    def test_foreign_and_locked(self):
        task = self.integration()
        self.git("worktree", "lock", str(task))
        with self.assertRaisesRegex(ValueError, "locked"):
            self.cli(*PRUNE)
        self.git("worktree", "unlock", str(task))
        marker = Path(self.git("rev-parse", "--absolute-git-dir", cwd=task)) / worktrees.MARK
        marker.unlink()
        with self.assertRaisesRegex(ValueError, "ownership"):
            self.cli(*PRUNE)
        self.assertTrue(task.is_dir())

    def test_invalid_pin_or_topic(self):
        with self.assertRaises(ValueError):
            self.cli("integration", "--topic", "../escape", "--apply")
        self.integration()
        with self.assertRaises(ValueError):
            self.cli("test", "--topic", TOPIC, "--pin", "HEAD", "--apply")
        self.git("update-ref", "-d", worktrees.MAIN)
        with self.assertRaisesRegex(ValueError, "cached"):
            self.cli(*PRUNE)

    def test_detached_commit_in_reflog(self):
        self.integration()
        pin = self.git("rev-parse", TOPIC)
        test = Path(self.cli("test", "--topic", TOPIC, "--pin", pin, "--apply")["path"])
        self.git("commit", "--allow-empty", "-m", "preserve", cwd=test)
        self.git("switch", "--detach", pin, cwd=test)
        with self.assertRaisesRegex(RuntimeError, "unverified"):
            self.cli("prune", "--topic", TOPIC, "--kind", "test", "--apply")
        self.assertTrue(test.exists())

    def test_integration_can_also_have_detached_work(self):
        task = self.integration()
        self.git("switch", "--detach", cwd=task)
        self.git("commit", "--allow-empty", "-m", "preserve detached work", cwd=task)
        self.git("switch", TOPIC, cwd=task)
        with self.assertRaisesRegex(RuntimeError, "unverified"):
            self.cli(*PRUNE)
        self.assertTrue(task.is_dir())

    def test_reconcile_refuses_exposing_private_files(self):
        task = self.integration()
        raw = self.main / "admin/.agents/transcripts/day/raw"
        raw.parent.mkdir(parents=True)
        raw.write_text("keep")
        (task / ".gitignore").write_text("ignored\n")
        self.git("commit", "-am", "unignore transcript", cwd=task)
        self.git("update-ref", worktrees.MAIN, TOPIC)
        with self.assertRaisesRegex(ValueError, "archive protection"):
            self.cli("reconcile", "--apply")
        self.git("check-ignore", str(raw), cwd=self.main)
        self.assertEqual(raw.read_text(), "keep")

    def test_reconcile_rejects_divergence(self):
        self.git("commit", "--allow-empty", "-m", "diverged", cwd=self.main)
        with self.assertRaisesRegex(RuntimeError, "unverified"):
            self.cli("reconcile", "--apply")

    def test_isolated_sparse_config_and_nested_refusal(self):
        primary = self.repo / "excluded/tracked"
        primary.write_text("keep")
        self.integration()
        self.assertEqual(primary.read_text(), "keep")
        self.assertEqual(self.git("status", "--porcelain"), "M excluded/tracked")
        self.assertEqual(self.git("config", "--worktree", "--bool", "core.sparseCheckout",
                                  cwd=self.main), "true")
        with (
            patch.dict(os.environ, {"FACTORY_WORKTREE_ROOT": str(self.main / "nested")}),
            self.assertRaisesRegex(ValueError, "outside"),
        ):
            self.cli("main", "--apply")
        self.assertFalse((self.main / "nested").exists())

    def test_incoming_ignored_file_collision(self):
        rel = "admin/ignored"
        task = self.integration()
        for directory, value in [(task, "conflict"), (self.main, "keep")]:
            (directory / rel).parent.mkdir(parents=True, exist_ok=True)
            (directory / rel).write_text(value)
        self.git("add", "-f", rel, cwd=task)
        self.git("commit", "-m", "conflict", cwd=task)
        self.git("update-ref", worktrees.MAIN, TOPIC)
        with self.assertRaisesRegex(ValueError, "overwrite"):
            self.cli("reconcile", "--apply")
        self.assertEqual((self.main / rel).read_text(), "keep")
