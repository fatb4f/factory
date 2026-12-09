"""Offline qualification of synthetic release counts. Run from the Factory root."""

import hashlib
import json
import platform
import resource
import statistics
import subprocess
import tempfile
import time
from datetime import UTC, datetime, timedelta
from importlib.metadata import version
from pathlib import Path

import fsspec
import ibis
import pyarrow as pa
import pyarrow.parquet as pq
from pydantic import ConfigDict, create_model

from monitoring.defensive.observations import Observation, snapshot
from runtime.ibis_adapter import lower_relational_plan
from runtime.marimo_adapter import filter_projection, render
from runtime.semantic_runtime import SemanticRuntime
from runtime.workbook import Workbook, WorkbookScope

PACKAGE = "./monitoring/analytics"
REG = Path("monitoring/oss-landscapes/misp/registration.json")


def digest(data):
    return "sha256:" + hashlib.sha256(data).hexdigest()


def cue(expr, data=None):
    cmd = ["cue", "export", PACKAGE, "-e", expr]
    if data is not None:
        cmd += ["json:", "-"]
    return json.loads(
        subprocess.check_output(
            cmd,
            input=json.dumps(data).encode() if data is not None else None,
            stderr=subprocess.PIPE,
        )
    )


def admitted_plan(receipt, proposed=None):
    # vet concrete input separately. Unification alone could fill missing evidence.
    subprocess.run(
        ["cue", "vet", "-c", PACKAGE, "json:", "-", "-d", "#Receipt"],
        input=json.dumps(receipt).encode(),
        check=True,
        stderr=subprocess.PIPE,
    )
    if receipt["registration"] != cue("profile")["registration"]:
        raise ValueError("incomplete registration")
    plan = cue("plan", {"input": receipt})
    if proposed is not None and proposed != plan:
        raise ValueError("unapproved plan or lineage")
    return plan


def registration(profile):
    raw = fsspec.filesystem("file").cat_file(str(REG))
    schedule = json.loads((REG.parent.parent / "schedule.json").read_bytes())
    if (
        json.loads(raw) != profile["registration"]
        or schedule["landscapes"]["misp"] != profile["registration"]
        or schedule["task"]["id"] != profile["task"]
    ):
        raise ValueError("registration or schedule drift")
    return raw


def fixture(n, profile):
    reg = profile["registration"]
    for i in range(n):
        stamp = datetime(2026, 11, 30, 14, tzinfo=UTC) + timedelta(seconds=i)
        yield Observation(
            kind="release",
            scope=reg["id"],
            source=reg["sources"][0],
            channel="releases",
            revision=None if i % 3 == 0 else f"v{i}",
            observedAt=stamp.isoformat(),
            run="fixture",
            digest=digest(f"row:{i}".encode())[7:],
        )


def recover(raw, expected, *, authorized):
    # Only in-memory fixture bytes may cross this local fallback boundary.
    if not authorized or raw is None:
        raise PermissionError("authorized local snapshot unavailable")
    if digest(raw) != expected:
        raise ValueError("stale or altered snapshot")
    return pq.read_table(pa.BufferReader(raw))


def on_remote_outage(fetch, local, expected, *, authorized):
    """Simulate a read outage. Never retry a permissions or integrity failure."""
    if not authorized:
        raise PermissionError("snapshot access denied")
    try:
        raw = fetch()
    except (TimeoutError, ConnectionError):
        raw = local
    return recover(raw, expected, authorized=authorized)


def lower(receipt, raw, dimension, db, *, authorized):
    plan = admitted_plan(receipt)
    table = recover(raw, plan["request"]["source"]["snapshotDigest"], authorized=authorized)
    if (
        table.schema.metadata is None
        or table.schema.metadata.get(b"schema") != cue("profile")["schema"].encode()
    ):
        raise ValueError("unsupported snapshot schema")
    reg = json.loads(dimension)
    if (
        reg != receipt["registration"]
        or digest(dimension) != plan["steps"][0]["right"]["snapshotDigest"]
    ):
        raise ValueError("registration lineage mismatch")
    refs = pa.table({"registered_scope": [reg["id"]], "registered_source": reg["sources"]})
    relations = {
        name: db.create_table(name, obj=value, temp=True)
        for name, value in (("releases", table), ("registration", refs))
    }
    lowered = lower_relational_plan(
        plan, relations, upstream_node=plan["request"]["source"]["snapshotDigest"]
    )
    return plan, lowered, table.num_rows


def normalized(result, profile):
    kinds = {"string": str, "int64": int}
    fields = {col["name"]: (kinds[col["type"]], ...) for col in profile["columns"]}
    model = create_model(
        "ReleaseCount", __config__=ConfigDict(strict=True, extra="forbid", frozen=True), **fields
    )
    if list(result.schema.names) != list(fields) or any(
        str(field.type) != col["type"]
        for field, col in zip(result.schema, profile["columns"], strict=True)
    ):
        raise ValueError(f"unexpected result schema {result.schema}")
    return [model.model_validate(row).model_dump() for row in result.to_pylist()]


class FixtureExecutor:
    def __init__(self, plan, records):
        self.plan = plan
        self.records = records

    def execute(self, request, *, snapshot, subject):
        source = self.plan["request"]["source"]
        if (
            request != self.plan["request"]
            or snapshot != source["snapshotDigest"]
            or subject != source["semanticRef"]
        ):
            raise ValueError("request, subject or snapshot changed")
        return {
            "rows": [
                {"id": row["source"], "cells": [{"field": k, "value": v} for k, v in row.items()]}
                for row in self.records
            ]
        }


def project(plan, records):
    source = plan["request"]["source"]
    subject, sha = source["semanticRef"], source["snapshotDigest"]
    book = Workbook(
        scope=WorkbookScope({}, subject, (), sha),
        runtime=SemanticRuntime({"identity": {"digest": sha}, "subjects": [subject]}),
        analytical_executor=FixtureExecutor(plan, records),
    )
    view = {
        "id": plan["id"],
        "presentation": "table",
        "source": {"kind": "analytical", "request": plan["request"]},
    }
    data = book.evaluate(view)
    data["provenance"].extend([plan["provenance"]["basis"][1], *source["provenance"][:2]])
    subprocess.run(
        ["cue", "vet", "-c", PACKAGE, "json:", "-", "-d", "#Result"],
        input=json.dumps(data).encode(),
        check=True,
    )
    params = {"row_ids": [r["source"] for r in records]}
    payload = render(filter_projection(data, **params))["payload"]
    replay = render(filter_projection(json.loads(json.dumps(data)), **params))["payload"]
    if (
        payload != replay
        or payload["metadata"] != {k: data[k] for k in ("subject", "snapshot", "provenance")}
        or payload["records"] != [{"_id": r["source"], **r} for r in records]
    ):
        raise ValueError("projection replay or lineage mismatch")
    return data


def run(n, profile):
    dimension = registration(profile)
    rows = list(fixture(n, profile))
    with tempfile.TemporaryDirectory() as tmp:
        start = time.perf_counter()
        path = snapshot([*rows, rows[0]], tmp, "fixture")
        raw = path.read_bytes()
        materialized = time.perf_counter()
        receipt = {
            "snapshot": digest(raw),
            "dimension": digest(dimension),
            "registration": json.loads(dimension),
            "coverage": "complete",
            "sealed": True,
        }
        db = ibis.duckdb.connect()
        try:
            plan, lowered, count = lower(receipt, raw, dimension, db, authorized=True)
            if count != n:
                raise ValueError("retry changed multiplicity")
            sql = str(ibis.to_sql(lowered.expression, dialect="bigquery"))
            before = time.perf_counter()
            result = lowered.expression.to_pyarrow()
            elapsed = time.perf_counter() - before
            records = normalized(result, profile)
        finally:
            db.disconnect()
        expected = [
            {
                "scope": rows[0].scope,
                "source": rows[0].source,
                "observations": n,
                "revisions": sum(row.revision is not None for row in rows),
            }
        ]
        if records != expected:
            raise ValueError("grain, ordering, multiplicity or null count mismatch")
        projection = project(plan, records)
        return {
            "input_rows": n,
            "retry_rows": 1,
            "parquet_bytes": len(raw),
            "materialization_ms": round(1000 * (materialized - start), 3),
            "query_ms": round(1000 * elapsed, 3),
            "records": records,
            "provenance": projection["provenance"],
            "bigquery_sql_sha256": digest(sql.encode()),
        }


def benchmark():
    profile = cue("profile")
    report = {
        "fixture": "synthetic",
        "platform": [platform.system(), platform.machine(), platform.python_version()],
        "versions": {
            p: version(p)
            for p in ("ibis-framework", "duckdb", "pyarrow", "pydantic", "fsspec", "dlt")
        },
        "bigquery": {
            "status": "compile-only",
            "equivalence": None,
            "bytes_scanned": None,
            "cost": None,
        },
        "schema": profile["columns"],
        "cases": [],
    }
    for n in profile["sizes"]:
        runs = [run(n, profile) for _ in range(profile["repetitions"])]
        timings = {}
        for key in ("materialization_ms", "query_ms"):
            samples = [r.pop(key) for r in runs]
            timings[key] = {"samples": samples, "median": statistics.median(samples)}
        if any(r != runs[0] for r in runs):
            raise ValueError("nonrepeatable result or provenance")
        report["cases"].append({**runs[0], **timings})
    report["process_maxrss_bytes"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * (
        1 if platform.system() == "Darwin" else 1024
    )
    return report


if __name__ == "__main__":
    print(json.dumps(benchmark(), indent=2))
