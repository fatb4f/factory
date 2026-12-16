"""Synthetic REST evidence. No credentials, requests, writes or source records."""

import argparse
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from factory_admin import github

KEY = "engineering:adapter:example:integration:example"
HEAD = "1" * 40
BASE = "2" * 40
OWNER = {"login": github.REPOSITORY.split("/")[0], "type": "User", "id": github.OWNER_ID}
BOT = {"login": github.CODEX_LOGIN, "type": "Bot"}


class GitHubTests(unittest.TestCase):
    def setUp(self):
        parser = argparse.ArgumentParser()
        github.register(parser.add_subparsers())
        self.args = parser.parse_args(["github", "--pr", "7", "--issue", "6", "--key", KEY])
        self.path = Path(self.enterContext(tempfile.TemporaryDirectory())) / "snapshot.json"
        self.pr = {
            "url": f"{github.API}/pulls/7", "number": 7, "state": "open", "draft": False,
            "body": f"Refs #6\n`{KEY}`", "head": {"sha": HEAD}, "user": {"id": 43},
            "base": {"ref": "main", "sha": BASE, "repo": {"full_name": github.REPOSITORY}},
        }
        self.issue = {"url": f"{github.API}/issues/6", "number": 6, "state": "open",
                      "body": f"factory-issue-key: {KEY}", "milestone": {"title": "P0"}}
        self.runs = [{
            "event": "pull_request", "path": path, "repository": {"full_name": github.REPOSITORY},
            "head_sha": HEAD, "status": "completed", "conclusion": "success",
            "run_number": 23, "run_attempt": 1,
            "pull_requests": [{"number": 7, "head": {"sha": HEAD}, "base": {"ref": "main", "sha": BASE}}],
        } for path in github.REQUIRED_WORKFLOWS]
        self.reviews = [{"pull_request_url": self.pr["url"], "commit_id": HEAD,
                         "user": actor, "state": "APPROVED"} for actor in (OWNER, BOT)]

    def replay(self):
        self.args.fixture = self.path
        self.path.write_text(json.dumps({"pr": self.pr, "issue": self.issue,
                                         "runs": self.runs, "reviews": self.reviews}))
        with patch.object(github, "_get", side_effect=AssertionError("unexpected live read")):
            return self.args.handler(self.args)

    def test_advisory_plan_and_milestone(self):
        report = self.replay()
        self.assertEqual(report["source"], "fixture")
        self.assertEqual(report["intent"], "keep-open")
        self.assertEqual(report["actions"], [])
        self.args.milestone = "P1"
        self.assertTrue(self.replay()["actions"])

    def test_own_issue_reconciliation_preserves_unmanaged_labels(self):
        self.args.key = github.ADMIN_ISSUE_KEY
        self.issue["body"] = f"factory-issue-key: {self.args.key}"
        self.pr["body"] = self.pr["body"].replace(KEY, self.args.key)
        self.issue["labels"] = [{"name": name} for name in ("factory", "state:blocked", "misc")]
        plan = self.replay()["managedLabelPlan"]
        self.assertEqual(plan["remove"], ["state:blocked"])
        self.assertCountEqual(plan["add"], set(github.ADMIN_LABELS) - {"factory"})

    def test_conflicting_dispositions(self):
        self.pr["body"] += "\nCloses #6"
        self.reviews.extend([r | {"state": "CHANGES_REQUESTED"} for r in self.reviews])
        report = self.replay()
        for field in ("ownerReview", "codexReview", "intent"):
            self.assertEqual(report[field], "conflict")

    def test_explicit_handoff_and_duplicate_evidence(self):
        handoff = json.dumps({"key": KEY, "issue": 6, "disposition": "close-on-merge"})
        self.pr["body"] += f"\n```factory-handoff\n{handoff}\n```"
        self.assertEqual(self.replay()["intent"], "conflict")
        self.pr["body"] = self.pr["body"].replace("Refs", "Closes")
        self.assertEqual(self.replay()["intent"], "close-on-merge")
        self.runs.append(self.runs[0] | {"conclusion": "failure"})
        self.assertEqual(self.replay()["ci"][self.runs[0]["path"]], "unverified")
        self.pr["user"] = OWNER
        self.assertEqual(self.replay()["ownerReview"], "unverified")

    def test_wrong_author_and_stale_review(self):
        self.reviews[0]["user"] = OWNER | {"id": 123}
        self.reviews[1]["user"] = BOT | {"type": "User"}
        self.assertEqual(self.replay()["ownerReview"], "unverified")
        self.assertEqual(self.replay()["codexReview"], "unverified")
        self.reviews[1].update(user=BOT, commit_id=BASE)
        self.assertEqual(self.replay()["codexReview"], "missing")
        self.reviews[1].update(commit_id=HEAD, state="COMMENTED")
        self.assertEqual(self.replay()["codexReview"], "inspect-comments")

    def test_stale_or_ambiguous_ci(self):
        path = self.runs[0]["path"]
        self.runs.append(self.runs[0] | {"run_attempt": 2, "conclusion": "failure"})
        self.assertEqual(self.replay()["ci"][path], "failure")
        self.runs.pop()
        self.runs[0]["pull_requests"][0]["base"]["sha"] = "3" * 40
        self.assertEqual(self.replay()["ci"][path], "unverified")
        self.runs[0]["head_sha"] = BASE
        self.assertEqual(self.replay()["ci"][path], "missing")

    def test_issue_marker_and_identity(self):
        self.issue["body"] += f"\nfactory-issue-key: {KEY}"
        with self.assertRaises(ValueError):
            self.replay()
        self.issue["body"] = f"factory-issue-key: {KEY}"
        self.pr["url"] = "https://example.invalid"
        with self.assertRaises(ValueError):
            self.replay()

    def test_impossible_issue_and_pr_pair(self):
        self.pr["base"]["sha"] = HEAD
        with self.assertRaisesRegex(ValueError, "revision mismatch"):
            self.replay()
        self.args.pr = self.args.issue
        with self.assertRaisesRegex(ValueError, "identifiers"):
            self.replay()

    def test_get_only_and_target_refresh(self):
        replies = [self.pr, self.issue, self.reviews,
                   {"workflow_runs": self.runs, "total_count": len(self.runs)}, self.pr]
        with patch.object(github.subprocess, "check_output", side_effect=map(json.dumps, replies)) as run:
            self.assertEqual(self.args.handler(self.args)["source"], "github")
            self.assertEqual(run.call_count, len(replies))
            for call in run.call_args_list:
                self.assertEqual(call.args[0][:6], ["gh", "api", "--hostname", "github.com", "--method", "GET"])
        replies[-1] = self.pr | {"head": {"sha": "3" * 40}}
        with patch.object(github, "_get", side_effect=replies), self.assertRaisesRegex(ValueError, "PR changed"):
            self.args.handler(self.args)

    def test_incomplete_history(self):
        with (
            patch.object(github, "_get", return_value={"workflow_runs": [], "total_count": 10}),
            self.assertRaisesRegex(ValueError, "incomplete"),
        ):
            github._pages("actions/runs", actions=True)
