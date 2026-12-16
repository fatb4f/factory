import json
import shutil
import tempfile
import unittest
from pathlib import Path

from common import HERE, digest, export, write
from project import project


class ProjectionTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.review = self.root / "review.json"
        discovery = (HERE / "assessment/discovery.json").read_bytes()
        (self.root / "discovery.json").write_bytes(discovery)
        artifacts = json.loads(discovery)["artifacts"]
        review = {"discovery": digest(discovery), "revision": "a" * 40, "receipts": {}}
        checks = export("checks")
        for cell, versions in export("matrix").items():
            d = self.root / cell
            (d / "source/scripts").mkdir(parents=True)
            manifest = {
                "revision": review["revision"],
                "substrate": "test-image",
                "inputs": {},
            }
            for tool, v in zip(("cpython", "cue"), versions):
                manifest[tool] = artifacts[v][tool]
            write(
                d / "runner-inventory.json",
                {
                    "image": "ubuntu-24.04",
                    "imageVersion": "test-image",
                    "actions": {
                        k: "b" * 40
                        for k in [
                            "actions/checkout",
                            "actions/setup-python",
                            "cue-lang/setup-cue",
                        ]
                    },
                    "uvVersion": "uv test",
                    "popplerVersion": "pdftotext version 24.02.0",
                },
            )
            manifest["inputs"]["runner-inventory"] = digest(
                (d / "runner-inventory.json").read_bytes()
            )
            for consumer, f in [
                ("ivac", "ivac-regulatory"),
                ("spaces", "chatgpt-spaces"),
            ]:
                for key, path in [
                    (consumer, d / f"source/scripts/requirements-{f}.txt"),
                    (consumer + "-lock", d / f"{consumer}.lock"),
                ]:
                    path.write_text(key)
                    manifest["inputs"][key] = digest(path.read_bytes())
            write(d / "manifest.json", manifest)
            receipt = {
                "manifest": digest((d / "manifest.json").read_bytes()),
                "checks": {},
            }
            for name in checks:
                log = d / f"{name}.log"
                log.write_text("synthetic successful check")
                receipt["checks"][name] = {
                    "status": "passed",
                    "durationNs": 1,
                    "peakRssKiB": 1,
                    "evidence": digest(log.read_bytes()),
                }
            write(d / "receipt.json", receipt)
            review["receipts"][cell] = digest((d / "receipt.json").read_bytes())
        write(self.review, review)

    def test_replay_and_rollback(self):
        previous = project(self.root, self.review)
        review = json.loads(self.review.read_bytes())
        review["revision"] = "f" * 40
        replacement = self.root / "replacement.json"
        write(replacement, review)
        with self.assertRaisesRegex(ValueError, "revision mismatch"):
            project(self.root, replacement)
        self.assertEqual(previous, project(self.root, self.review))

    def test_restore_prior_review_after_new_selection(self):
        previous = project(self.root, self.review)
        with tempfile.TemporaryDirectory() as tmp:
            successor = Path(tmp) / "matrix"
            shutil.copytree(self.root, successor)
            review = json.loads(self.review.read_bytes())
            review["revision"] = "b" * 40
            for cell in review["receipts"]:
                manifest = successor / cell / "manifest.json"
                receipt = successor / cell / "receipt.json"
                write(
                    manifest,
                    {
                        **json.loads(manifest.read_bytes()),
                        "revision": review["revision"],
                    },
                )
                write(
                    receipt,
                    {
                        **json.loads(receipt.read_bytes()),
                        "manifest": digest(manifest.read_bytes()),
                    },
                )
                review["receipts"][cell] = digest(receipt.read_bytes())
            write(successor / "review.json", review)
            self.assertNotEqual(previous, project(successor, successor / "review.json"))
        self.assertEqual(previous, project(self.root, self.review))

    def test_changed_evidence(self):
        (self.root / "baseline/contracts.log").write_text("different")
        with self.assertRaisesRegex(ValueError, "evidence"):
            project(self.root, self.review)

    def test_substituted_artifact(self):
        p = self.root / "python/manifest.json"
        value = json.loads(p.read_bytes())
        value["cue"]["digest"] = digest(b"other")
        write(p, value)
        with self.assertRaisesRegex(ValueError, "mismatch"):
            project(self.root, self.review)

    def test_failed_check_with_matching_digests(self):
        receipt = self.root / "baseline/receipt.json"
        value = json.loads(receipt.read_bytes())
        value["checks"]["ivac"]["status"] = "failed"
        write(receipt, value)
        review = json.loads(self.review.read_bytes())
        review["receipts"]["baseline"] = digest(receipt.read_bytes())
        write(self.review, review)
        with self.assertRaisesRegex(ValueError, "failed evidence"):
            project(self.root, self.review)

    def test_changed_lock(self):
        (self.root / "combined/spaces.lock").write_text("changed")
        with self.assertRaisesRegex(ValueError, "spaces-lock mismatch"):
            project(self.root, self.review)
