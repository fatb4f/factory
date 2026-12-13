"""Validate public handoffs and private conversation joins against their CUE owner."""

import json
from pathlib import Path
import subprocess
import unittest


ROOT = Path(__file__).resolve().parents[1]
PACKAGE = "./contracts/state"


class WorkspaceTrackingTests(unittest.TestCase):
    def setUp(self):
        output = subprocess.check_output(
            ["cue", "export", PACKAGE, "-e", "workspaceReconciliationHandoff"],
            cwd=ROOT,
        )
        self.handoff = json.loads(output)
        self.pull_request = {
            "number": 900,
            "headBranch": self.handoff["worktree"]["branch"],
            "headRevision": "b" * 40,
        }
        self.binding = {
            "issueKey": self.handoff["issue"]["key"],
            "conversationRef": "fixture-conversation",
            "hostRef": "fixture-host",
            "worktreePath": "/fixture/worktree",
            "branch": self.handoff["worktree"]["branch"],
            "executionRevision": "c" * 40,
        }

    def assert_contract(self, schema, instance, valid):
        result = subprocess.run(
            ["cue", "vet", "-c", PACKAGE, "json:", "-", "-d", schema],
            cwd=ROOT, input=json.dumps(instance), text=True, capture_output=True,
        )
        self.assertEqual(result.returncode == 0, valid, result.stderr)

    def test_provisioning_snapshot_and_head_bound_pr(self):
        self.assertNotIn("pullRequest", self.handoff)
        self.assert_contract("#WorkspaceTracking", self.handoff, True)
        self.handoff["pullRequest"] = self.pull_request
        self.assert_contract("#WorkspaceTracking", self.handoff, True)
        self.assert_contract(
            "#PrivateWorkspaceTracking", {"handoff": self.handoff, "binding": self.binding}, True
        )

    def test_public_handoff_rejects_private_fields(self):
        for field in ["conversationRef", "hostRef", "worktreePath", "codexSessionRef"]:
            with self.subTest(field=field):
                self.assert_contract("#WorkspaceTracking", {**self.handoff, field: "private"}, False)

    def test_mismatched_issue_branch_and_pr_evidence(self):
        issue = self.handoff["issue"]
        worktree = self.handoff["worktree"]
        for update in [
            {"issue": {**issue, "key": self.handoff["umbrella"]["key"]}},
            {"issue": {**issue, "number": self.handoff["umbrella"]["number"]}},
            {"worktree": {**worktree, "branch": "contracts/1-different-task"}},
            {"pullRequest": {**self.pull_request, "headBranch": "contracts/1-different-task"}},
            {"pullRequest": {**self.pull_request, "number": issue["number"]}},
            {"pullRequest": {**self.pull_request, "headRevision": "missing"}},
            {"pullRequest": {"number": self.pull_request["number"]}},
        ]:
            with self.subTest(update=update):
                self.assert_contract("#WorkspaceTracking", {**self.handoff, **update}, False)

    def test_active_workspace_identity_collisions(self):
        def record(tree, *, project="ivac", host="host-a", repository="fixture", endpoint="endpoint-a",
                   session=None, workspace=None):
            checkout = {
                "repository": repository, "worktree": tree, "head": "a" * 40, "branch": None,
                "checkoutMode": "full", "evidence": "checkout-read",
            }
            item = {"projectID": project, "hostID": host, "checkout": checkout}
            if session is not None:
                item["codex"] = {
                    "endpoint": endpoint, "session": session, "worktree": tree,
                    "sessionReceipt": "session-read",
                }
            if workspace is not None:
                item["desktop"] = {
                    "workspace": workspace, "worktree": tree, "provisioner": "unknown",
                    "associationReceipt": "workspace-read",
                }
            return item

        active = record("tree-a", session="session-a", workspace="workspace-a")
        shared_projection = record("tree-a", project="monitoring")
        for key, value in [("head", "d" * 40), ("branch", "other")]:
            with self.subTest(conflicting_checkout_observation=key):
                conflicting = shared_projection | {"checkout": shared_projection["checkout"] | {key: value}}
                self.assert_contract("#WorkspaceBindingInventory", {"bindings": [active, conflicting]}, False)
        for name, other, valid in [
            ("session bound to a second tree", record("tree-b", session="session-a"), False),
            ("workspace bound to a second tree", record("tree-b", workspace="workspace-a"), False),
            ("session bound to another execution host",
             record("tree-a", host="host-b", session="session-a"), False),
            ("workspace bound to another repository",
             record("tree-a", project="monitoring", repository="other", workspace="workspace-a"), False),
            ("shared checkout reports a conflicting repository without a client binding",
             record("tree-a", project="monitoring", repository="other"), False),
            ("distinct sessions and workspaces", record("tree-b", session="session-b", workspace="b"), True),
            ("same session name on a different endpoint", record("tree-b", endpoint="b", session="session-a"), True),
            ("same workspace name on a different host", record("tree-b", host="host-b", workspace="workspace-a"), True),
            ("shared checkout for different projects",
             record("tree-a", project="monitoring", session="session-a", workspace="workspace-a"), True),
            ("unbound checkout", record("tree-b"), True),
        ]:
            with self.subTest(case=name):
                self.assert_contract("#WorkspaceBindingInventory", {"bindings": [active, other]}, valid)

    def test_private_binding_requires_observed_references(self):
        for field in self.binding:
            with self.subTest(field=field):
                binding = self.binding.copy()
                del binding[field]
                self.assert_contract(
                    "#PrivateWorkspaceTracking", {"handoff": self.handoff, "binding": binding}, False
                )
        for field, invalid in [
            ("issueKey", self.handoff["umbrella"]["key"]),
            ("branch", "contracts/1-different-task"),
            ("executionRevision", "unverified"),
        ]:
            with self.subTest(field=field, invalid=invalid):
                self.assert_contract(
                    "#PrivateWorkspaceTracking",
                    {"handoff": self.handoff, "binding": {**self.binding, field: invalid}}, False,
                )


if __name__ == "__main__":
    unittest.main()
