"""Offline tests. No cloud client or production baseline is opened."""

import json
import subprocess
import tempfile
import unittest
from copy import deepcopy
from datetime import datetime
from decimal import Decimal
from pathlib import Path
from zoneinfo import ZoneInfo

import pyarrow as pa
import pyarrow.parquet as pq
from pydantic import ValidationError

from monitoring.analytics import qualify as q
from monitoring.defensive.observations import Observation, snapshot


class Qualification(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.profile = q.cue("profile")
        cls.dimension = q.registration(cls.profile)
        cls.receipt = {
            "snapshot": "sha256:" + "a" * 64,
            "dimension": q.digest(cls.dimension),
            "registration": json.loads(cls.dimension),
            "coverage": "complete",
            "sealed": True,
        }
        cls.plan = q.admitted_plan(cls.receipt)

    def test_duckdb_workbook_and_bigquery_compiler(self):
        report = q.run(self.profile["sizes"][0], self.profile)
        self.assertEqual(report["records"][0]["revisions"], 8)
        self.assertEqual(report["records"][0]["observations"], 12)

    def test_bad_acquisition_and_failed_seal(self):
        for patch in (
            {"coverage": "partial"},
            {"sealed": False},
            {"snapshot": "unknown"},
            {
                "registration": {
                    **self.receipt["registration"],
                    "sources": ["https://example.org/fake"],
                }
            },
        ):
            with self.subTest(patch=patch), self.assertRaises(subprocess.CalledProcessError):
                q.admitted_plan({**self.receipt, **patch})
        for key in self.receipt:
            with self.subTest(missing=key), self.assertRaises(subprocess.CalledProcessError):
                q.admitted_plan({k: v for k, v in self.receipt.items() if k != key})

    def test_reject_unapproved_join_metric_and_lineage(self):
        for attack in ("join", "metric", "source"):
            plan = deepcopy(self.plan)
            if attack == "join":
                plan["steps"][0]["on"][0]["left"] = "run"
            elif attack == "metric":
                plan["steps"][2]["measures"][0]["op"] = "sum"
            else:
                plan["request"]["source"]["provenance"][0] = "invented"
            plan["request"]["operations"] = plan["steps"]
            with self.subTest(attack=attack), self.assertRaises(ValueError):
                q.admitted_plan(self.receipt, plan)
            with self.subTest(cue_attack=attack), self.assertRaises(subprocess.CalledProcessError):
                q.cue("plan", {"input": self.receipt, "plan": plan})

    def test_workbook_rejects_replay_on_another_snapshot(self):
        executor = q.FixtureExecutor(self.plan, [])
        request = self.plan["request"]
        with self.assertRaises(ValueError):
            executor.execute(
                request, snapshot="sha256:" + "b" * 64, subject=request["source"]["semanticRef"]
            )

    def test_strict_schema(self):
        sample = next(q.fixture(1, self.profile)).model_dump()
        for extra in ({"revision": 14}, {"inferred": True}, {"source": None}):
            with self.subTest(extra=extra), self.assertRaises(ValidationError):
                Observation.model_validate({**sample, **extra})
        with self.assertRaises(ValueError):
            q.normalized(pa.table({"scope": ["x"], "observations": ["1"]}), self.profile)

    def test_local_recovery_and_immutable_history(self):
        rows = list(q.fixture(3, self.profile))
        with tempfile.TemporaryDirectory() as tmp:
            path = snapshot(rows, tmp, "prior")
            raw = path.read_bytes()
            with self.assertRaises(FileExistsError):
                snapshot(rows[:1], tmp, "prior")
            sha = q.digest(raw)
            self.assertEqual(q.recover(raw, sha, authorized=True).num_rows, 3)
            for data, allowed, error in (
                (None, True, PermissionError),
                (raw, False, PermissionError),
                (raw + b" ", True, ValueError),
            ):
                with self.subTest(allowed=allowed), self.assertRaises(error):
                    q.recover(data, sha, authorized=allowed)
            self.assertEqual(path.read_bytes(), raw)

    def test_outage_fallback(self):
        from unittest.mock import Mock

        with tempfile.TemporaryDirectory() as tmp:
            raw = snapshot(list(q.fixture(2, self.profile)), tmp, "cached").read_bytes()
        sha = q.digest(raw)
        offline = Mock(side_effect=TimeoutError)
        self.assertEqual(q.on_remote_outage(offline, raw, sha, authorized=True).num_rows, 2)
        with self.assertRaises(PermissionError):
            q.on_remote_outage(offline, None, sha, authorized=True)
        with self.assertRaises(PermissionError):
            q.on_remote_outage(offline, raw, sha, authorized=False)
        self.assertEqual(offline.call_count, 2)
        with self.assertRaises(PermissionError):
            q.on_remote_outage(Mock(side_effect=PermissionError), raw, sha, authorized=True)
        with self.assertRaises(ValueError):
            q.on_remote_outage(lambda: raw + b"x", raw, sha, authorized=True)

    def test_arrow_parquet(self):
        source = pa.table(
            {
                "value": pa.array([Decimal("9876543210.123456"), None], type=pa.decimal128(20, 6)),
                "time": pa.array(
                    [
                        datetime(2026, 11, 1, 1, 30, tzinfo=ZoneInfo("America/Toronto"), fold=i)
                        for i in range(2)
                    ],
                    type=pa.timestamp("us", tz="America/Toronto"),
                ),
                "nested": pa.array([{"tags": ["a", None]}, {"tags": []}]),
            }
        )
        buf = pa.BufferOutputStream()
        pq.write_table(source, buf)
        recovered = pq.read_table(pa.BufferReader(buf.getvalue()))
        self.assertTrue(source.equals(recovered))
        self.assertEqual(source.schema, recovered.schema)

    def test_dlt_frozen_schema(self):
        # Isolate dlt configuration and database from both the repository and the user.
        import os
        import sys

        with tempfile.TemporaryDirectory() as tmp:
            env = {
                **os.environ,
                "DLT_DATA_DIR": tmp,
                "RUNTIME__DLTHUB_TELEMETRY": "false",
                "HOME": tmp,
                "DLT_PROJECT_DIR": tmp,
            }
            subprocess.run(
                [sys.executable, "-I", str(Path(__file__).with_name("frozen_schema.py").resolve())],
                check=True,
                cwd=tmp,
                env=env,
                timeout=60,
            )


if __name__ == "__main__":
    unittest.main()
