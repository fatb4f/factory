"""Shared public metadata projection. Never persist watch text or item identifiers."""

from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import subprocess
from zoneinfo import ZoneInfo

from pydantic import BaseModel, ConfigDict


PACKAGE = "./monitoring/defensive"


def export(package, expression):
    return json.loads(subprocess.check_output(["cue", "export", str(package), "-e", expression]))


def vet(value, definition):
    subprocess.run(["cue", "vet", "-c", PACKAGE, "json:", "-", "-d", definition],
                   input=json.dumps(value).encode(), check=True)


def digest(data):
    return hashlib.sha256(data).hexdigest()


class Observation(BaseModel):
    model_config = ConfigDict(strict=True, frozen=True, extra="forbid")
    kind: str
    scope: str
    source: str
    channel: str
    revision: str | None
    observedAt: str
    run: str
    digest: str
    entity: str | None = None


def normalize(report, runs):
    for scope, result in report["standards"].items():
        for release in result.get("releases", []):
            kind = "release" if release["version"] else "release-channel-check"
            yield Observation(kind=kind, scope=scope, source=release["source"],
                              channel="releases", revision=release["version"] or release["commit"],
                              observedAt=result["observedAt"], run=report["landscapeRun"],
                              digest=report["landscapeSHA256"])
    for evidence in runs:
        for item in evidence["items"].values():
            for fact in item["facts"]:
                for ref in fact["citations"]:
                    # Preserve revision identity without copying record text to the snapshot.
                    raw = json.dumps(ref, sort_keys=True, separators=(",", ":")).encode()
                    yield Observation(kind="citation", scope=item["stream"], source=ref["source"],
                                      channel=ref["channel"], revision=digest(ref["revision"].encode()),
                                      observedAt=evidence["checkedAt"], run=evidence["run_id"],
                                      digest=digest(raw))


def validated(rows):
    unique = list(dict.fromkeys(rows))
    vet([row.model_dump() for row in unique], "#Observations")
    return unique


def snapshot(rows, directory, run):
    """Write a new versioned Parquet file, without replacing an earlier observation."""
    import pyarrow as pa
    import pyarrow.parquet as pq

    if not run or Path(run).name != run:
        raise ValueError("invalid snapshot ID")
    rows = validated(rows)
    version = export(PACKAGE, "schemaVersion")
    schema = pa.schema([(key, pa.timestamp("us", tz="UTC") if key == "observedAt" else pa.string())
                        for key in Observation.model_fields] + [("torontoDate", pa.date32())],
                       metadata={"schema": version})
    values = []
    for row in rows:
        stamp = datetime.fromisoformat(row.observedAt).astimezone(timezone.utc)
        values.append({**row.model_dump(), "observedAt": stamp,
                       "torontoDate": stamp.astimezone(ZoneInfo("America/Toronto")).date()})
    table = pa.Table.from_pylist(values, schema=schema)
    target = Path(directory) / f"{run}.parquet"
    destination = pa.BufferOutputStream()
    pq.write_table(table, destination)
    with target.open("xb") as handle:
        handle.write(destination.getvalue())
    return target


def compare(paths):
    """Compare weekly version counts by scope. Co-occurrence implies no dependency."""
    import ibis
    import pyarrow.parquet as pq

    version = export(PACKAGE, "schemaVersion").encode()
    paths = [Path(path).resolve(strict=True) for path in paths]
    for path in paths:
        if not path.is_file() or any(ch in str(path) for ch in "*?[]"):
            raise ValueError("expected a local snapshot file")
        if (pq.read_schema(path).metadata or {}).get(b"schema") != version:
            raise ValueError("unsupported observation snapshot")
    db = ibis.duckdb.connect()
    try:
        rows = db.read_parquet([str(p) for p in paths]).distinct()
        weekly = rows.group_by(week=rows.torontoDate.truncate("W"), scope=rows.scope,
                               kind=rows.kind).aggregate(
            observations=rows.count(), revisions=ibis.struct({"source": rows.source, "channel": rows.channel,
                                    "revision": rows.revision}).nunique(where=rows.revision.notnull()))
        refs = rows.filter(rows.kind == "reference")
        shared = refs.group_by("entity").aggregate(formats=refs.channel.nunique())
        matched = shared.filter(shared.formats > 1).count().execute()
        periods = weekly.order_by("week", "scope", "kind").to_pyarrow().to_pylist()
        for period in periods:
            period["week"] = period["week"].isoformat()
        return {"weekly": periods, "crossFormatReportIDs": int(matched)}
    finally:
        db.disconnect()


def record_counts(counts):
    from opentelemetry import metrics

    meter = metrics.get_meter("factory.monitoring")
    counter = meter.create_counter("factory.monitoring.observations", unit="{observation}")
    for kind, count in counts.items():
        counter.add(count, {"factory.monitoring.kind": kind})


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Compare explicit local observation snapshots.")
    parser.add_argument("snapshots", nargs="+", type=Path)
    print(json.dumps(compare(parser.parse_args().snapshots), sort_keys=True, indent=2))
