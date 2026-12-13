"""Exercise private observation contracts with synthetic histories and receipts."""

from copy import deepcopy
import json
from pathlib import Path
import subprocess
import unittest


ROOT = Path(__file__).resolve().parents[1]
HEAD = "a" * 40
REVIEW_HEAD = "b" * 64
PROFILE = "sha256:" + "e" * 64
BASELINE = "c" * 40
ENDPOINT = "fixture-endpoint"
SESSION = "fixture-session"


def event(state, **observations):
    return {"state": state, "evidence": ["fixture-read/" + state], **observations}


def history(lifecycle, subject, events):
    return {
        "lifecycle": lifecycle,
        "subject": subject,
        "events": [
            {**entry, "observedAt": f"2026-01-01T00:{index:02}:00Z"}
            for index, entry in enumerate(events)
        ],
    }


def host_events():
    events = [
        event("booted"),
        event("manager-ready", manager="systemd"),
        event("qualified", qualificationReceipt="qualification"),
        event("runtime-admitted", admission={
            "scope": "runtime-effects", "effectiveRevision": BASELINE, "decisionReceipt": "decision",
            "evaluationReceipt": "evaluation",
        }),
        event("initialized", releaseRevision=HEAD),
        event("app-server-active", endpoint=ENDPOINT, service={
            "manager": "systemd-user", "activation": "manual", "effectiveUID": 1001,
            "invocation": "fixture-invocation",
        }),
    ]
    return [{**entry, "bootRef": "fixture-boot"} for entry in events]


def work_events(tree):
    events = [
        event("checkout-observed", head=HEAD, profileDigest=PROFILE),
        event("checkout-qualified", head=HEAD, profileDigest=PROFILE, qualificationReceipt="qual-1", checkout={
            "contentsReceipt": "contents", "uvReceipt": "uv", "executionInstructionsReceipt": "exec",
        }),
        event("session-bound", head=HEAD, profileDigest=PROFILE, session=SESSION, endpoint=ENDPOINT),
        event("reviewed", head=HEAD, profileDigest=PROFILE, reviewReceipt="review", reviewInstructionsReceipt="rules"),
        event("integrated", integrationRevision="d" * 40),
        event("retired", retirementReceipt="removed"),
    ]
    return [
        event("issue-resolved", issueKey="engineering:project:fixture:work:task"),
        event("baseline-resolved", projectID="ivac", governanceRevision=BASELINE),
        *[{**entry, "worktree": tree} for entry in events],
    ]


def interaction_events(endpoint):
    events = [
        event("endpoint-qualified", capabilityReceipt="qualified"),
        event("desktop-paired", pairingReceipt="paired"),
        event("workspace-associated", workspace="workspace-a", session=SESSION, attachmentReceipt="attachment-1",
              conversationInstructionsReceipt="conversation"),
        event("android-accessible", session=SESSION, transportReceipt="mobile-read"),
        event("disconnected"),
    ]
    return [{**entry, "endpoint": endpoint} for entry in events]


def binding(tree):
    return {
        "projectID": "ivac", "hostID": "host-a",
        "checkout": {
            "repository": "fixture", "worktree": tree, "head": HEAD, "branch": None,
            "checkoutMode": "sparse", "sparseContentsReceipt": "checkout-read", "evidence": "git-read",
        },
        "desktop": {
            "workspace": "workspace-a", "worktree": tree, "provisioner": "unknown",
            "associationReceipt": "desktop-read",
        },
        "codex": {
            "endpoint": ENDPOINT, "session": SESSION, "worktree": tree, "sessionReceipt": "codex-read",
        },
    }


class LifecycleTests(unittest.TestCase):
    def assert_contract(self, package, schema, instance, valid):
        result = subprocess.run(
            ["cue", "vet", "-c", package, "json:", "-", "-d", schema],
            input=json.dumps(instance), text=True, cwd=ROOT, capture_output=True,
        )
        self.assertEqual(result.returncode == 0, valid, result.stderr)

    def assert_history(self, lifecycle, events, valid=True, subject="subject-a"):
        self.assert_contract(
            "./contracts/state", "#WorkspaceLifecycleHistory", history(lifecycle, subject, events), valid
        )

    def assert_inventory(self, bindings, valid=True):
        self.assert_contract(
            "./contracts/state/workspace-bindings:bindings", "#RegisteredWorkspaceBindingInventory",
            {"bindings": bindings}, valid,
        )

    def test_host_boot_and_separate_admission(self):
        events = host_events()
        self.assert_history("host", events)
        self.assert_history("host", events[:3])
        self.assert_history("host", events[:3] + events[4:], False)
        self.assert_history("host", [*events[:3], interaction_events(ENDPOINT)[1]], False)
        self.assert_history("host", events + events, False)
        reboot = [{**entry, "bootRef": "fixture-next-boot"} for entry in host_events()]
        self.assert_history("host", events + reboot, False)
        reboot[-1]["service"]["invocation"] = "fixture-next-invocation"
        self.assert_history("host", events + reboot, False)
        reboot[3]["admission"]["evaluationReceipt"] = "next-boot-evaluation"
        self.assert_history("host", events + reboot)
        self.assert_history("host", events + reboot[1:], False)
        replacement = deepcopy(events[-3:])
        replacement[1]["releaseRevision"] = REVIEW_HEAD
        replacement[-1]["service"]["invocation"] = "fixture-replacement"
        self.assert_history("host", events + replacement[1:], False)
        self.assert_history("host", events + replacement, False)
        replacement[0]["admission"]["evaluationReceipt"] = "replacement-evaluation"
        self.assert_history("host", events + replacement)
        replacement[-1]["service"]["invocation"] = events[-1]["service"]["invocation"]
        self.assert_history("host", events + replacement, False)
        for key, value in [("activation", "automatic"), ("manager", "systemd-system"), ("effectiveUID", 0)]:
            with self.subTest(service_field=key):
                changed = deepcopy(events)
                changed[-1]["service"][key] = value
                self.assert_history("host", changed, False)

    def test_worktree_revision_and_requalification(self):
        events = work_events("tree-a")
        self.assert_history("work", events)
        self.assert_history("work", events[:3] + events[4:], False)
        for field, value in [("head", REVIEW_HEAD), ("profileDigest", "sha256:" + "f" * 64)]:
            for index in [3, 4, 5]:
                with self.subTest(changed=field, state=events[index]["state"]):
                    changed = deepcopy(events)
                    changed[index][field] = value
                    self.assert_history("work", changed, False)
            new_checkout = [{**entry, field: value} for entry in events[2:6]]
            self.assert_history("work", events[:5] + new_checkout, False)
            new_checkout[1]["qualificationReceipt"] = "qual-2"
            self.assert_history("work", events[:5] + new_checkout + events[6:])
            self.assert_history("work", events[:5] + new_checkout[1:], False)
        self.assert_history("work", events[:5] + work_events("tree-b")[2:5], False)

    def test_client_disconnect_and_reattachment(self):
        events = interaction_events(ENDPOINT)
        for endpoint in [ENDPOINT, "new-endpoint"]:
            reattached = interaction_events(endpoint)
            self.assert_history("interaction", events + reattached, False)
            reattached[2]["attachmentReceipt"] = "new-attachment"
            self.assert_history("interaction", events + reattached, False)
            reattached[3]["transportReceipt"] = "new-mobile-read"
            self.assert_history("interaction", events + reattached)
        for index in [1, 2, 3, 4]:
            with self.subTest(state=events[index]["state"]):
                changed = deepcopy(events)
                changed[index]["endpoint"] = "wrong-endpoint"
                self.assert_history("interaction", changed, False)
        changed = deepcopy(events)
        changed[3]["session"] = "wrong-session"
        self.assert_history("interaction", changed, False)
        self.assert_history("interaction", events[:2] + events[3:], False)
        self.assert_history("interaction", events + events[2:], False)

    def test_observations_order_by_instant_across_timezones(self):
        record = history("interaction", "attachment-a", interaction_events(ENDPOINT)[:2])
        record["events"][0]["observedAt"] = "2026-01-01T02:00:00.1+02:00"
        record["events"][1]["observedAt"] = "2026-01-01T00:00:00.2Z"
        self.assert_contract("./contracts/state", "#WorkspaceLifecycleHistory", record, True)
        record["events"][1]["observedAt"] = "2026-01-01T00:00:00.09Z"
        self.assert_contract("./contracts/state", "#WorkspaceLifecycleHistory", record, False)

    def test_each_event_requires_evidence(self):
        for lifecycle, events in [
            ("host", host_events()), ("work", work_events("tree-a")),
            ("interaction", interaction_events(ENDPOINT)),
        ]:
            for index, entry in enumerate(events):
                with self.subTest(lifecycle=lifecycle, state=entry["state"]):
                    changed = deepcopy(events[:index + 1])
                    changed[-1]["evidence"] = []
                    self.assert_history(lifecycle, changed, False)
        for lifecycle, events, index, path in [
            ("host", host_events(), 3, ("admission", "decisionReceipt")),
            ("work", work_events("tree-a"), 3, ("checkout", "executionInstructionsReceipt")),
            ("work", work_events("tree-a"), 5, ("reviewInstructionsReceipt",)),
            ("interaction", interaction_events(ENDPOINT), 2, ("conversationInstructionsReceipt",)),
            ("interaction", interaction_events(ENDPOINT), 3, ("transportReceipt",)),
        ]:
            with self.subTest(lifecycle=lifecycle, missing=path):
                record = events[index]
                for field in path[:-1]:
                    record = record[field]
                del record[path[-1]]
                self.assert_history(lifecycle, events, False)

    def test_independent_worktrees_and_client_lifetimes(self):
        self.assert_history("work", work_events("tree-a"), subject="work-a")
        active = work_events("tree-b")[:5]
        self.assert_history("work", active, subject="work-b")
        disconnected = interaction_events(ENDPOINT)
        self.assert_history("interaction", disconnected)
        self.assert_history("work", active + [disconnected[-1]], False)
        self.assert_history("interaction", disconnected + [active[-1]], False)

    def test_registered_projects_private_bindings_and_idempotent_inventory(self):
        first, second = binding("tree-a"), binding("tree-b")
        second["desktop"]["workspace"] = "workspace-b"
        second["codex"]["session"] = "session-b"
        self.assert_inventory([first, second])
        self.assert_inventory([first, first], False)
        # Git-only inventories and a detached HEAD do not require a Desktop workspace.
        self.assert_inventory([{key: first[key] for key in ["projectID", "hostID", "checkout"]}])
        for project_id in ["fixture-unregistered", "security"]:
            with self.subTest(project=project_id):
                self.assert_inventory([{**first, "projectID": project_id}], False)
        for consumer in ["desktop", "codex"]:
            with self.subTest(consumer=consumer):
                changed = deepcopy(first)
                changed[consumer]["worktree"] = "tree-b"
                self.assert_inventory([changed], False)
        del first["checkout"]["sparseContentsReceipt"]
        self.assert_inventory([first], False)


if __name__ == "__main__":
    unittest.main()
