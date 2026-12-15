"""Use synthetic byte snapshots and a fresh checkout-relative inventory."""

from copy import deepcopy
import json
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "admin/scripts"))
import reconcile as admin
import observe


class ReconciliationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.plan = admin.policy()
        cls.sample = admin.measure(cls.plan)
        cls.history = admin.append(cls.plan, cls.sample)
        cls.head = cls.history["entries"][-1]["digest"]

    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.tree = Path(directory.name)
        self.top = self.tree / self.plan["ci"]["fixtureRoot"]
        shutil.copytree(ROOT / self.plan["ci"]["fixtureRoot"], self.top)
        self.worker = self.top / "worker"

    def results(self):
        return admin.assess(admin.measure(self.plan, self.tree))

    def test_replay(self):
        admin.verify(self.plan, self.history, self.head)
        check = admin.report(self.plan, self.history, self.sample["evaluatedAt"])
        self.assertEqual(check["counts"], dict(total=6, matched=6, unknown=0, drift=0))
        self.assertEqual(check["status"], "agreement")
        self.assertEqual(check["actions"], ["retain"])
        self.assertEqual(check["checkpoint"], self.head)

    def test_policy_digest_covers_entrypoint_and_nested_modules(self):
        contracts = self.tree / "admin/contracts"
        shutil.copytree(ROOT / "admin/contracts", contracts)
        with patch.object(admin, "ROOT", self.tree):
            baseline = admin.fingerprint(self.plan)
            for name in ("main.cue", "modules/governance.cue"):
                with self.subTest(source=name):
                    source = contracts / name
                    original = source.read_bytes()
                    # Hold the exported plan constant to isolate source hashing.
                    source.write_bytes(original + b"\n// Synthetic edit.\n")
                    self.assertNotEqual(admin.fingerprint(self.plan), baseline)
                    source.write_bytes(original)
                    self.assertEqual(admin.fingerprint(self.plan), baseline)

    def test_changed_manifest_also_invalidates_its_lock(self):
        file = self.worker / "pyproject.toml"
        file.write_text(file.read_text().replace("0.1.0", "0.1.1"))
        result = self.results()
        self.assertEqual(result["status"], "drift")
        self.assertEqual([(r["owner"],r["capability"]) for r in result["rows"]
                          if r["disposition"] == "confirmed-drift"],
                         [("worker", "pyproject"), ("worker", "lock-freshness")])

    def test_drift_is_not_repaired_and_can_follow_agreement(self):
        lock = self.worker / "uv.lock"
        amended = lock.read_bytes() + b"\n# different bytes\n"
        lock.write_bytes(amended)
        prior = deepcopy(self.history)
        history = admin.append(self.plan, admin.measure(self.plan, self.tree), prior, self.head)
        self.assertEqual(prior, self.history)
        self.assertEqual(lock.read_bytes(), amended)
        result = admin.report(self.plan, history, admin.millis())
        self.assertEqual(result["status"], "drift")
        self.assertEqual(result["counts"]["drift"], 1)
        admin.verify(self.plan, history, result["checkpoint"])
        with self.assertRaisesRegex(ValueError, "checkpoint mismatch"):
            admin.verify(self.plan, prior, result["checkpoint"])

    def test_missing_lock_is_incomplete(self):
        (self.worker / "uv.lock").unlink()
        result = self.results()
        self.assertEqual(result["status"], "incomplete")
        self.assertEqual(result["counts"]["unknown"], 2)
        self.assertFalse((self.worker / "uv.lock").exists())

    def test_nonzero_uv_is_not_automatically_stale(self):
        fake = subprocess.CompletedProcess(["uv"], 2, b"", b"missing interpreter")
        with patch("observe.subprocess.run", return_value=fake):
            self.assertIsNone(observe.freshness((self.worker / "pyproject.toml").read_bytes(),
                                                (self.worker / "uv.lock").read_bytes()))

    def test_digest_including_rehashed_tamper(self):
        for part, expected in [("lock", "witness mismatch"), ("digest", "entry digest mismatch"),
                               ("revision", "wrong policy"), ("policyDigest", "wrong policy")]:
            with self.subTest(part=part):
                entry = deepcopy(self.history["entries"][0])
                if part == "lock":
                    entry["sample"]["observations"][0][part] = admin.digest("substitution")
                    entry["digest"] = admin.digest({k:v for k,v in entry.items() if k != "digest"})
                elif part == "digest":
                    entry[part] = admin.digest("forged")
                else:
                    entry["sample"][part] = "a"*40 if part=="revision" else admin.digest("new")
                with self.assertRaisesRegex(ValueError, expected):
                    admin.verify(self.plan, {"entries": [entry]}, self.head)

    def test_no_widening_or_path_escape(self):
        for name in ["../elsewhere", "/etc", "./x", "one//two"]:
            with self.assertRaisesRegex(ValueError, "invalid relative"):
                observe.confined(self.tree, name)
        lock = self.worker / "uv.lock"
        lock.unlink()
        lock.symlink_to(self.top / "uv.lock")
        with self.assertRaisesRegex(ValueError, "symlink"):
            self.results()
        self.worker.rename(self.top / "renamed")
        self.worker.symlink_to(self.top / "renamed", target_is_directory=True)
        with self.assertRaisesRegex(ValueError, "unsafe project root"):
            self.results()

    def test_ancestor_workspace_and_invalid_tool(self):
        for text, complaint in [("[tool.uv.workspace]\nmembers=['worker']", "ancestor workspace"),
                                ("tool=5", "invalid ancestor")]:
            (self.top / "pyproject.toml").write_text(text)
            with self.assertRaisesRegex(ValueError, complaint):
                self.results()

    def test_owner_drift_is_not_a_match(self):
        project = deepcopy(self.plan["inventory"]["projects"][1])
        project["desired"]["pyproject"] = admin.digest("unreviewed")
        with self.assertRaisesRegex(ValueError, "owner projection"):
            admin.check_owner_projection(project)

    def test_reject_impossible_tooling_and_replay_window(self):
        sample = deepcopy(self.sample)
        sample["tooling"]["python"]="3.0.0"
        with self.assertRaisesRegex(ValueError, "python"):
            admin.vet("#Sample", sample)
        for now in [self.sample["evaluatedAt"]-1, self.sample["evaluatedAt"]+3600000]:
            with self.assertRaisesRegex(ValueError, "future or expired"):
                admin.report(self.plan, self.history, now)
        with self.assertRaisesRegex(ValueError, "duplicate JSON key"):
            json.loads('{"a": 1, "a": 1}', object_pairs_hook=admin.unique)
