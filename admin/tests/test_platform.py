"""Synthetic controls for admission, delivery, projection and the locked CLI."""

import json
import subprocess
import tempfile
import unittest
from copy import deepcopy
from pathlib import Path
from unittest.mock import patch

from factory_admin import generated, policy
from factory_admin.__main__ import parser
from scripts.contract_io import ROOT

CLI = ROOT / "admin/factory-admin"
KEY = "engineering:adapter:example:integration:sample"
HEAD, BASE = "a" * 40, "b" * 40


def sample():
    return {
        "id": "thread", "project": "admin", "summary": "Synthetic decision.",
        "issueKey": KEY, "milestone": 1, "issue": 2,
        "files": [{"path": f"thread/{name}", "sha256": "e" * 64}
                  for name in ("raw.md", "summary.json")],
    }


def delivery():
    return {
        "conversation": sample(),
        "issue": {"key": KEY, "number": 2, "milestone": 1},
        "integration": {"branch": "feat/2-sample", "head": HEAD},
        "pr": {"number": 3, "issueKey": KEY, "base": BASE,
               "head": HEAD, "disposition": "keep-open"},
        "ci": {"head": HEAD, "base": BASE,
               **dict.fromkeys(generated.REQUIRED_WORKFLOWS, "success")},
        "codex": {"head": HEAD, "reviewer": generated.CODEX_LOGIN, "outcome": "approved"},
        "acceptance": {"head": HEAD, "ownerID": generated.OWNER_ID, "decision": "accepted"},
        "delivered": "c" * 40,
    }


def proposal():
    return {
        "id": "sample", "root": "sample", "authority": "sample/contract.cue",
        "instructions": "sample/AGENTS.md", "canonicalSpace": "verified-privately",
        "evidence": "https://github.com/fatb4f/factory/issues/1",
        "objective": "Synthetic admission check.", "deliverables": ["sample/output.json"],
        "integrations": [{"target": "admin/contracts/main.cue", "via": "JSON"}],
        "dependencies": [], "validation": ["validate a sample"], "runtime": "cue",
    }


class PlatformTests(unittest.TestCase):
    def test_project_deliverables_and_runtime(self):
        valid = proposal()
        policy.vet("#Admission", valid)
        policy.vet("#Admission", valid | {"runtime": "python", "profile": "sample/profile.cue",
                                             "manifest": "sample/pyproject.toml", "lock": "sample/uv.lock"})
        for delta in [{"integrations": []}, {"deliverables": []}, {"root": "other"},
                      {"deliverables": ["foreign/data"]}, {"deliverables": ["sample/../data"]},
                      {"runtime": "python"}, {"lock": "sample/uv.lock"},
                      {"validation": []}, {"activate": True}, {"canonicalSpace": "unknown"}]:
            with self.subTest(delta=delta), self.assertRaises(ValueError):
                policy.vet("#Admission", valid | delta)

    def test_delivery_identity_and_revision(self):
        valid = delivery()
        policy.vet("#Delivery", valid)
        for section, key, value in [
            ("issue", "number", 9), ("issue", "milestone", 3), ("issue", "key", KEY + "-x"),
            ("integration", "branch", "feat/99-other"), ("pr", "head", BASE),
            ("ci", "base", HEAD), ("ci", generated.REQUIRED_WORKFLOWS[0], "skipped"),
            ("codex", "reviewer", "unknown"), ("codex", "head", BASE),
            ("acceptance", "ownerID", 0), ("acceptance", "decision", "conflict"),
        ]:
            bad = deepcopy(valid)
            bad[section][key] = value
            with self.subTest(section=section, key=key), self.assertRaises(ValueError):
                policy.vet("#Delivery", bad)
        with self.assertRaises(ValueError):
            policy.vet("#Delivery", valid | {"delivered": BASE})
        bad = deepcopy(valid)
        bad["pr"]["base"] = bad["ci"]["base"] = HEAD
        with self.assertRaises(ValueError):
            policy.vet("#Delivery", bad)
        with self.assertRaises(ValueError):
            policy.vet("#Delivery", valid | {"pr": valid["pr"] | {"number": 2}})
        del valid["ci"][generated.REQUIRED_WORKFLOWS[0]]
        with self.assertRaises(ValueError):
            policy.vet("#Delivery", valid)

    def test_daily_integrity(self):
        row = sample()
        data = {"date": "2024-01-02", "records": [row]}
        policy.vet("#Daily", data)
        for delta in [{"date": "2024-02-31"}, {"records": [row, row]},
                      {"records": [row | {"files": row["files"][1:]}]},
                      {"records": [row | {"project": "other"}]}]:
            with self.assertRaises(ValueError):
                policy.vet("#Daily", data | delta)

    def test_projection_and_permission_drift(self):
        platform = policy.current()
        self.assertEqual(platform["effects"]["explicitApply"], ["worktrees", "conversations"])
        self.assertEqual(platform["github"]["workflows"], list(generated.REQUIRED_WORKFLOWS))
        with patch.object(policy, "PLATFORM_DIGEST", "0" * 64), self.assertRaises(ValueError):
            policy.current()
        self.assertEqual(parser().parse_args(["worktrees"]).action, "list")

    def test_apply_requires_the_full_flag(self):
        for cmd in ("worktrees", "conversations"):
            with self.subTest(cmd=cmd), patch("sys.stderr"), self.assertRaises(SystemExit) as error:
                parser().parse_args([cmd, "--app"])
            self.assertEqual(error.exception.code, 2)

    def test_locked_cli_from_outside_checkout(self):
        with tempfile.TemporaryDirectory() as temp:
            directory = Path(temp)
            for name, data in [("proposal", proposal()), ("delivery", delivery())]:
                (directory / name).write_text(json.dumps(data))
            result = subprocess.check_output(
                [CLI, "validate", "--admission", "proposal", "--delivery", "delivery"],
                cwd=directory,
            )
            self.assertEqual(set(json.loads(result).values()), {"passed"})
            report = json.loads(subprocess.check_output(
                [CLI, "upkeep", "--source", temp, "--date", "2024-01-02"], cwd=directory,
            ))
            self.assertEqual(report["daily"]["status"], "incomplete")
            self.assertEqual(report["platform"], "Factory Next")
            self.assertFalse((directory / "2024-01-02").exists())
