"""Offline public/private handoffs, GitHub readback and publication retries."""

from copy import deepcopy
import json
import unittest
from unittest.mock import patch

from monitoring.governance import handoff as h, pending


class Handoff(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.policy = json.loads(h.read("cue", "export", h.PACKAGE, "-e", "policy"))

    def setUp(self):
        self.root = dict(number=10, key=self.policy["rootKey"])
        self.issue = dict(number=11, key="engineering:adapter:monitoring.example:qualification:fixture")
        self.branch = "test/11-fixture"
        self.ws = dict(repository=self.policy["repository"], governanceRevision="a" * 40,
                       issue=self.issue, umbrella=self.root,
                       worktree=dict(branch=self.branch, baselineRevision="b" * 40))
        self.record = dict(scope="engineering", checkout="full", parents=[self.root], workspace=self.ws)

    def test_private_binding(self):
        binding = dict(issueKey=self.issue["key"], branch=self.branch, hostRef="private-host",
                       worktreePath="/private/task", conversationRef="private-thread", executionRevision="c"*40)
        public = h.project(self.record, binding)
        self.assertEqual(public, h.project(self.record))
        self.assertNotIn("private", json.dumps(public))
        for change in [dict(branch="fix/12-other"), dict(issueKey=self.root["key"]), dict(hostRef="")]:
            with self.assertRaisesRegex(ValueError, "^invalid private session binding$"):
                h.project(self.record, {**binding, **change})
        with self.assertRaises(ValueError):
            h.project(dict(self.record, binding=binding))

    def test_ancestry_and_scope(self):
        self.assertEqual(h.project(self.record)["stage"], "worktree")
        sub = dict(number=22, key="engineering:project:monitoring:architecture:subgroup")
        self.ws["umbrella"] = sub
        self.record["parents"] = [sub, self.root]
        self.assertEqual(h.project(self.record)["parents"][0], sub)
        for parents in [[self.root], [sub], [sub, sub, self.root], [sub, self.issue, self.root]]:
            with self.assertRaises(ValueError):
                h.project(dict(self.record, parents=parents))
        with self.assertRaises(ValueError):
            h.project(dict(self.record, checkout="sparse"))
        h.project(dict(self.record, checkout="sparse", scope="montreal-maker-resources"))
        for key in ["engineering:adapter:x:unknown:test", "evidence:project:x:case:fixture"]:
            self.issue["key"] = key
            with self.assertRaises(ValueError):
                h.project(self.record)

    def test_weekly_identity(self):
        self.record.update(scope="weekly-publication", monday="2031-01-06")
        self.issue["key"] = self.policy["weeklyKeyPrefix"] + self.record["monday"]
        h.project(self.record)
        for change in [dict(scope="engineering"), dict(checkout="sparse"), dict(monday="2031-01-13")]:
            with self.assertRaises(ValueError):
                h.project(dict(self.record, **change))
        self.record["monday"] = "2031-01-07"
        self.issue["key"] = self.policy["weeklyKeyPrefix"] + self.record["monday"]
        with self.assertRaises(ValueError):
            h.project(self.record)

    def test_ci_does_not_imply_integration(self):
        self.ws["pullRequest"] = dict(number=12, headBranch=self.branch, headRevision="c"*40)
        self.record.update(target="main", baseRevision="d"*40, status="open", workflows={})
        self.assertEqual(h.project(self.record)["validation"], "incomplete")
        for n, path in enumerate(self.policy["workflows"], 1):
            self.record["workflows"][path] = dict(head="c"*40, base="d"*40, runID=n, result="success")
        passed = h.project(self.record)
        self.assertEqual((passed["stage"], passed["validation"]), ("open", "passed"))
        for change in [dict(stage="integrated"), dict(mergeRevision="e"*40), dict(target="other"),
                       dict(status="merged"), dict(baseRevision="f"*40)]:
            with self.assertRaises(ValueError):
                h.project(dict(self.record, **change))
        self.record.update(status="merged", mergeRevision="e"*40, onMain=False)
        self.assertEqual(h.project(self.record)["stage"], "awaiting-readback")
        self.record["onMain"] = True
        self.assertEqual(h.project(self.record)["stage"], "integrated")
        for change in [dict(headRevision="a"*40), dict(headBranch="test/11-other")]:
            bad = deepcopy(self.record)
            bad["workspace"]["pullRequest"].update(change)
            with self.assertRaises(ValueError):
                h.project(bad)

    def test_native_parent(self):
        def raw(issue):
            return dict(number=issue["number"], html_url=f"https://github.com/fatb4f/factory/issues/{issue['number']}",
                        body="\n".join(["factory-schema: factory.tracker/v1", "factory-origin: engineering-intent",
                            "factory-issue-key: " + issue["key"], "factory-entity-kind: " + issue["key"].split(":")[1],
                            "factory-entity-id: " + issue["key"].split(":")[2]]))
        with patch.object(h, "github", side_effect=[raw(self.issue), raw(self.root)]):
            self.assertEqual(h.lineage(self.policy, 11, self.issue["key"]), (self.issue, [self.root]))
        with patch.object(h, "github", side_effect=[raw(self.issue), raw(self.issue)]):
            with self.assertRaises(ValueError):
                h.lineage(self.policy, 11, self.issue["key"])
        with self.assertRaises(ValueError):
            h.issue_ref(dict(raw(self.issue), body=raw(self.issue)["body"] + "\nfactory-issue-key: ambiguous"))

    def test_pr_readback(self):
        repo = self.policy["repository"]
        url = f"https://github.com/{repo}/issues/"
        body = f"- `factory-issue-key`: `{self.issue['key']}`\r\n{url}11\r\n{url}10"
        end = dict(repo=dict(full_name=repo))
        pr = dict(number=12, head=dict(end, sha="c"*40, ref=self.branch),
                  base=dict(end, sha="d"*40, ref="main"), draft=True, state="open",
                  updated_at="sample", body=body, merged=False)
        pages = [dict(total_count=0, workflow_runs=[])]
        with patch.object(h, "github", side_effect=[pr, pages, pr]):
            h.observe_pr(self.record, self.policy, 12)
            self.assertEqual(h.project(self.record)["stage"], "draft")
        with patch.object(h, "github", side_effect=[pr, pages, dict(pr, updated_at="later")]):
            with self.assertRaisesRegex(ValueError, "changed"):
                h.observe_pr(self.record, self.policy, 12)
        with patch.object(h, "github", return_value=dict(pr, body=body.replace(url+"10", url+"101"))):
            with self.assertRaisesRegex(ValueError, "parent URL"):
                h.observe_pr(self.record, self.policy, 12)

    def test_latest_workflow_for_this_pr_and_pair(self):
        pr = dict(number=12, base=dict(sha="a"*40, ref="main"), head=dict(sha="c"*40))
        path = self.policy["workflows"][0]
        run = dict(id=1, event="pull_request", head_sha="c"*40, pull_requests=[pr],
                   path=".github/workflows/" + path, status="completed", conclusion="success")
        for change in [dict(head_sha="a"*40), dict(event="push"), dict(pull_requests=[]),
                       dict(pull_requests=[dict(pr, number=13)]), dict(path=path)]:
            self.assertEqual(h.workflows(self.policy, pr, [dict(run, **change)]), {})
        runs = [dict(run, id=2, conclusion="failure"), run]
        self.assertEqual(h.workflows(self.policy, pr, runs)[path]["result"], "failed")

    def test_pending_candidates(self):
        task = "world.engineering-signals.monitor"
        day = "2031-01-06"
        ledger = dict(task_id=task, last_run_at="2031-01-07T00:59:00Z")
        self.assertEqual(pending.day(ledger, task), day)
        with self.assertRaises(ValueError):
            pending.day(dict(ledger, last_run_at="2031-01-06T09:00:00"), task)
        def fake(main, head, current):
            current[task] = day
            return dict(head=head, ledgers={task: day}, sources=[
                dict(target="engineering-signals", record="https://fixture.invalid/item", revision="v1")])
        with patch.object(pending, "candidate", side_effect=fake):
            result = pending.compare("a"*40, ["b"*40, "c"*40])
        self.assertEqual(len(result["stale"]), 2)
        overlap, = result["overlaps"]
        self.assertTrue(overlap["tasks"][0]["sameDay"])
        self.assertEqual(len(overlap["repeatedSources"]), 1)
