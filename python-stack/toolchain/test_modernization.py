"""Regression cases for reviewing and projecting a measured modern toolchain."""

import json
import tempfile
import unittest
from pathlib import Path

from common import HERE, digest, write
from modern_project import project


class ReviewTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.review_path = self.root / "review.json"
        self.run = "https://github.com/fatb4f/factory/actions/runs/23/job/45"
        snapshot = (HERE / "assessment/discovery.json").read_bytes()
        (self.root / "discovery.json").write_bytes(snapshot)
        cells = json.loads((HERE / "assessment/modern/matrix.json").read_bytes())
        self.review = {
            "discovery": digest(snapshot),
            "revision": cells["full"]["revision"],
            "hostedRun": self.run,
            "previousSelection": self.put(
                "previous-selection.json",
                {
                    "active": self.put("previous-manifest.json", {"fixture": "old"}),
                    "retired": [],
                    "review": "prior review",
                },
            ),
            "receipts": {},
        }
        self.review["runnerInventory"] = self.put(
            "runner-inventory.json",
            {
                "image": "ubuntu-24.04",
                "imageVersion": "test-image",
                "actions": {
                    k: "a" * 40
                    for k in (
                        "actions/setup-python",
                        "actions/checkout",
                        "cue-lang/setup-cue",
                    )
                },
                "uvVersion": cells["full"]["resolver"]["version"],
                "popplerVersion": cells["full"]["converter"],
                "measurement": digest(b"pending"),
                "runId": "23",
                "attempt": "1",
                "packages": self.put("runner-packages.tsv", []),
            },
        )
        for cell, data in cells.items():
            (self.root / cell).mkdir()
            data["substrate"] = "test-image"
            data["lock"] = self.put(cell + "/common.lock", ["fixture-lock"])
            data["roots"] = self.put(cell + "/roots.json", ["fixture-package"])
            for name, check in data["checks"].items():
                if cell == "full":
                    check["status"] = "passed"
                check["evidence"] = self.put(f"{cell}/{name}.log", ["fixture-log"])
            self.review["receipts"][cell] = self.put(f"{cell}/measurement.json", data)
        (self.root / "acceptance").mkdir()
        receipt = self.review["receipts"]["full"]
        inventory = json.loads((self.root / "runner-inventory.json").read_bytes())
        inventory["measurement"] = receipt
        self.review["runnerInventory"] = self.put("runner-inventory.json", inventory)
        accepted = {"hostedRun": self.run, "receipt": receipt, "evidence": {}}
        for owner in ("platform", "ivac", "spaces", "native-binding", "observatory"):
            accepted["evidence"][owner] = self.put(
                f"acceptance/{owner}.json",
                {
                    "owner": owner,
                    "receipt": receipt,
                    "hostedRun": self.run,
                    "decision": "accepted",
                    "references": ["test-fixture"],
                },
            )
        self.review["consumerAcceptance"] = self.put(
            "consumer-acceptance.json", accepted
        )
        write(self.review_path, self.review)

    def put(self, name, value):
        path = self.root / name
        write(path, value)
        return digest(path.read_bytes())

    def test_project(self):
        projection = project(self.root, self.review_path)
        self.assertEqual(projection["receipt"], self.review["receipts"]["full"])
        self.assertEqual(
            projection["rollback"],
            digest((self.root / "previous-manifest.json").read_bytes()),
        )

    def test_tampered_log(self):
        self.put("full/native.log", ["different"])
        with self.assertRaisesRegex(ValueError, "digest mismatch"):
            project(self.root, self.review_path)

    def test_unqualified_full(self):
        for field, value, message in [
            ("substrate", "local-linux", "hosted inventory"),
            ("status", "failed", "failed qualification"),
        ]:
            with self.subTest(field=field):
                path = self.root / "full/measurement.json"
                original = path.read_bytes()
                data = json.loads(original)
                if field == "status":
                    data["checks"]["analytics"][field] = value
                else:
                    data[field] = value
                self.review["receipts"]["full"] = self.put(
                    "full/measurement.json", data
                )
                write(self.review_path, self.review)
                with self.assertRaisesRegex(ValueError, message):
                    project(self.root, self.review_path)
                path.write_bytes(original)


if __name__ == "__main__":
    unittest.main()
