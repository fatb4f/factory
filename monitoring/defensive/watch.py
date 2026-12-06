"""Read-only Monday projection over an OSS candidate and published Cyber deltas."""

from collections import Counter
from datetime import datetime, timedelta, timezone
from functools import cache
import json
from pathlib import Path
import subprocess
import sys

from pydantic import ConfigDict, create_model

from .observations import digest, export, normalize, validated

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "projects/cyber-incidents/upstream-monitor"))
import publish
import ttp
sys.path.insert(0, str(ROOT / "scripts"))
from landscape_registration import acquire_schedule


@cache
def citation_type():
    # The profile vets semantics first. Generate the identity from its required
    # string fields only. Optional publication dates do not create new revisions.
    fields = export("./" + str(publish.PROFILE), "[for k, _ in #Citation {k}]")
    return create_model("Citation", __config__=ConfigDict(strict=True, frozen=True),
                        **{name: (str, ...) for name in fields})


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
    local = observed.astimezone(ttp.TORONTO)
    end = local.replace(hour=0, minute=0, second=0) - timedelta(days=local.weekday())
    return end.date().isoformat(), tuple(
        datetime.combine(day, datetime.min.time(), ttp.TORONTO).astimezone(timezone.utc).strftime(stamp)
        for day in ttp.window(end.date().isoformat())
    )


def project(path):
    # Validate exactly the bytes read, including all non-security scopes.
    data = path.read_bytes()
    subprocess.run(["cue", "vet", "-c", ".", "json:", "-", "-d", "#LandscapeRun"],
                   input=data, check=True)
    run = json.loads(data)
    if run["schedule"] != acquire_schedule(Path.cwd()):
        raise ValueError("candidate schedule differs from current registrations")
    revision = subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()
    if run["authority_revision"] != revision:
        raise ValueError("check out the candidate's pinned authority revision")
    monday, (start, end) = previous_week(run["run_id"])
    stack = export("./python-stack:pythonstack", "pythonStack")
    runs = list(ttp.sealed_runs(monday))
    result = {
        "schema": "factory.security-standards.weekly/v1",
        "stack": {"id": stack["id"], "version": stack["version"]},
        "landscapeRun": run["run_id"], "authority": revision,
        "landscapeSHA256": digest(data),
        "standards": standards(run),
        "cyber": {"startInclusive": start, "endExclusive": end,
                  **aggregate(runs)},
    }
    return result, validated(normalize(result, runs))


def report(path):
    return project(path)[0]
