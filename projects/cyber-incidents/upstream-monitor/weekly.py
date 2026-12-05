"""Read-only Monday projection over an OSS candidate and published Cyber deltas."""

import argparse
from collections import Counter
from datetime import datetime, timedelta, timezone
from functools import cache
import hashlib
import json
from pathlib import Path
import subprocess
import sys
from zoneinfo import ZoneInfo

from pydantic import ConfigDict, create_model

import publish

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "scripts"))
from landscape_registration import acquire_schedule


def export(package, expression):
    return json.loads(subprocess.check_output(["cue", "export", str(package), "-e", expression]))


@cache
def citation_type():
    # The profile vets semantics first. Generate the identity from its required
    # string fields only. Optional publication dates do not create new revisions.
    fields = export("./" + str(publish.PROFILE), "[for k, _ in #Citation {k}]")
    return create_model("Citation", __config__=ConfigDict(strict=True, frozen=True),
                        **{name: (str, ...) for name in fields})


def sealed_runs(start, end):
    """Follow the pointer, never a directory listing or a caller-supplied path."""
    pointer = publish.read_json(publish.POINTER)
    publish.vet(pointer, "#Pointer")
    run = pointer["run_id"]
    while run and run >= start:
        directory = publish.WATCH / "runs" / run
        evidence = publish.read_json(directory / "evidence.json")
        files, expected = publish.checked_run(evidence)
        if expected["run_id"] != run or (pointer and pointer != expected):
            raise ValueError("watch pointer or predecessor identity mismatch")
        if any(path.read_bytes() != data for path, data in files.items()):
            raise ValueError("watch publication differs from its sealed projection")
        if run < end:
            yield evidence
        pointer = None
        run = evidence["previous_run"]  # checked_run enforces strict descent


def aggregate(runs):
    citation = citation_type()
    streams = {stream: {"updates": Counter(), "items": set(), "references": set(),
                        "basis": Counter()} for stream in publish.STREAMS}
    lineage = []
    for evidence in runs:
        lineage.append({
            "run": evidence["run_id"], "authority": evidence["authority_revision"],
            "evidenceBlob": publish.blob(publish.encode(evidence)),
            "gaps": sorted([g["source"], g["channel"]] for g in evidence["coverageGaps"]),
        })
        for key, item in evidence["items"].items():
            bucket = streams[item["stream"]]
            bucket["items"].add(key)
            bucket["updates"][item["disposition"]] += 1
            for fact in item["facts"]:
                bucket["basis"][fact["basis"]] += 1
                for ref in fact["citations"]:
                    bucket["references"].add(citation.model_validate(ref))

    for bucket in streams.values():
        bucket["distinctItems"] = len(bucket.pop("items"))
        refs = bucket.pop("references")
        bucket["distinctCitations"] = len(refs)
        bucket["citationsByChannel"] = Counter(f"{r.source}/{r.channel}" for r in refs)
    status = "published_deltas_only" if lineage else "no_publications"
    if any(run["gaps"] for run in lineage):
        status = "coverage_gap"
    return {"coverage": status, "runs": lineage, "streams": streams}


def standards(run):
    results = {}
    for key in export(".", "securityStandards"):
        result = run["results"][key]
        entry = {"status": result["status"]}
        if result["status"] != "coverage_gap":
            entry["observedAt"] = result["snapshot"]["observedAt"]
            entry["releases"] = [
                {"source": obs["source"], "version": obs.get("version"),
                 "commit": obs.get("head_commit"), "evidence": obs["evidence"]}
                for obs in result["observations"] if obs["channel"] == "releases"
            ]
        if "baselineRun" in result:
            entry["baselineRun"] = result["baselineRun"]
        results[key] = entry
    return results


def previous_week(run_id):
    """Toronto Monday boundaries expressed as sortable UTC watch run IDs."""
    stamp = "%Y%m%dT%H%M%SZ"
    observed = datetime.strptime(run_id, stamp).replace(tzinfo=timezone.utc)
    local = observed.astimezone(ZoneInfo("America/Toronto"))
    end = local.replace(hour=0, minute=0, second=0) - timedelta(days=local.weekday())
    return tuple(t.astimezone(timezone.utc).strftime(stamp) for t in (end - timedelta(days=7), end))


def report(path):
    # Validate exactly the bytes read, including all non-security scopes.
    data = path.read_bytes()
    subprocess.run(["cue", "vet", "-c", ".", "json:", "-", "-d", "#LandscapeRun"],
                   input=data, check=True)
    run = json.loads(data)
    if run["schedule"] != acquire_schedule():
        raise ValueError("candidate schedule differs from current registrations")
    revision = subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()
    if run["authority_revision"] != revision:
        raise ValueError("check out the candidate's pinned authority revision")
    start, end = previous_week(run["run_id"])
    stack = export("./python-stack:pythonstack", "pythonStack")
    return {
        "schema": "factory.security-standards.weekly/v1",
        "stack": {"id": stack["id"], "version": stack["version"]},
        "landscapeRun": run["run_id"], "authority": revision,
        "landscapeSHA256": hashlib.sha256(data).hexdigest(),
        "standards": standards(run),
        "cyber": {"startInclusive": start, "endExclusive": end,
                  **aggregate(sealed_runs(start, end))},
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("evidence", type=Path, help="current OSS run evidence JSON")
    args = parser.parse_args()
    try:
        print(json.dumps(report(args.evidence), indent=2, sort_keys=True))
    except (OSError, ValueError, KeyError, subprocess.CalledProcessError) as exc:
        parser.exit(1, f"Weekly projection unavailable: {exc}\n")
