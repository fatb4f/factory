"""Synthetic daily exports, never Desktop history or user files."""

import argparse
import json
import subprocess
import tempfile
import unittest
from datetime import date
from pathlib import Path
from unittest.mock import patch

from factory_admin import conversations as conv


class ConversationTests(unittest.TestCase):
    day = date(2024, 1, 3)

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name) / "repo"
        subprocess.run(["git", "init", "-q", str(self.root)], check=True)
        self.ignore = self.root / "admin/.gitignore"
        self.ignore.parent.mkdir()
        self.ignore.write_text("/.agents/transcripts/\n")
        self.source = Path(temp.name) / "inbox"
        self.folder = self.source / self.day.isoformat() / "thread-1"
        self.dest = self.root / conv.ARCHIVE / self.day.isoformat()
        self.generated = self.folder / "generated" / "asset.bin"
        self.generated.parent.mkdir(parents=True)
        self.generated.write_bytes(b"\x00\xff")
        self.raw = self.folder / "raw.md"
        self.raw.write_bytes(b"synthetic\r\n")
        self.meta = self.folder / "summary.json"
        self.info = {"project": "admin", "summary": "  Synthetic summary  ", "issue": 7,
                         "issueKey": "engineering:adapter:admin:feature:test", "milestone": 2}
        self.meta.write_text(json.dumps(self.info))

    def capture(self):
        return conv.capture(self.root, self.source, self.day, apply=True)

    def test_cli_plan_preserve_verify_repeat(self):
        parser = argparse.ArgumentParser()
        conv.register(parser.add_subparsers())
        args = parser.parse_args(["conversations", "--date", str(self.day),
                                  "--source", str(self.source)])
        args.root = self.root
        plan = args.handler(args)
        self.assertEqual(plan["files"], 3)
        self.assertFalse(plan["verified"])
        self.assertFalse(self.dest.parent.exists())
        first = self.capture()
        self.assertTrue(first["created"])
        self.assertEqual(first["archiveCandidates"], 1)
        for src, path in [(self.raw, "thread-1/raw.md"), (self.meta, "thread-1/summary.json"),
                          (self.generated, "generated/thread-1/asset.bin")]:
            self.assertEqual(src.read_bytes(), (self.dest / path).read_bytes())
        index = json.loads((self.dest / "index.json").read_bytes())
        self.assertEqual(index["records"][0]["summary"], "Synthetic summary")
        self.assertEqual(index["records"][0]["issueKey"], self.info["issueKey"])
        self.assertEqual(self.capture(), {**first, "created": False})
        self.assertNotIn("thread-1", json.dumps(first))

    def test_unclassified_source_or_foreign_project_stays_out(self):
        (self.folder.parent / "unknown").write_text("other")
        self.meta.write_text(json.dumps(dict(self.info, project="other")))
        report = self.capture()
        self.assertEqual(report["unclassified"], 2)
        self.assertFalse(self.dest.exists())
        self.meta.write_text(json.dumps(self.info))
        self.assertEqual(self.capture()["archiveCandidates"], 0)
        self.assertFalse((self.dest / "unknown").exists())

    def test_reject_unignored_or_tracked(self):
        for pattern in ["", "/.agents/transcripts/*\n!/.agents/transcripts/*/\n"]:
            self.ignore.write_text(pattern)
            with self.assertRaises(ValueError):
                self.capture()
        self.ignore.write_text("/.agents/transcripts/\n")
        self.capture()
        subprocess.run(["git", "-C", str(self.root), "add", "-f", str(self.dest)], check=True)
        with self.assertRaises(ValueError):
            self.capture()

    def test_detect_source_change_and_output_corruption(self):
        self.capture()
        self.raw.write_text("changed")
        with self.assertRaises(ValueError):
            self.capture()
        original = self.dest / "thread-1/raw.md"
        self.assertEqual(original.read_bytes(), b"synthetic\r\n")
        self.raw.write_bytes(original.read_bytes())
        original.unlink()
        with self.assertRaises(ValueError):
            self.capture()

    def test_reject_invalid_or_ambiguous_metadata(self):
        for payload in [json.dumps(dict(self.info, issueKey="wrong")),
                        '{"project":"admin","project":"other"}', json.dumps(dict(self.info, issue=0))]:
            with self.subTest(payload=payload), self.assertRaises(ValueError):
                self.meta.write_text(payload)
                self.capture()
        self.assertFalse(self.dest.exists())

    def test_reject_input_and_destination_links(self):
        self.generated.unlink()
        self.generated.symlink_to(self.raw)
        with self.assertRaises(ValueError):
            self.capture()
        self.generated.unlink()
        (self.root / "admin/.agents").symlink_to(self.source, target_is_directory=True)
        with self.assertRaises(ValueError):
            self.capture()
        self.assertFalse((self.source / "transcripts").exists())

    def test_missing_day_and_private_diagnostics(self):
        args = argparse.Namespace(root=self.root, source=self.source, date=date(2024, 1, 4), apply=True)
        with self.assertRaisesRegex(ValueError, "daily export unavailable"):
            conv.handle(args)
        args.date = self.day
        with (
            patch.object(conv, "vet", side_effect=RuntimeError("private diagnostic")),
            self.assertRaises(ValueError) as raised,
        ):
            conv.handle(args)
        self.assertNotIn("private", str(raised.exception))
        self.assertFalse(self.dest.exists())
