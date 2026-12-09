"""Export selected Monitoring JSON runs for the read-only Review Desk Collections Browser."""

import argparse
from pathlib import Path
import sys

from .project import check_run, decode, encode, project


def collections(runs):
    if not runs:
        raise ValueError("expected at least one run")
    for run in runs:
        check_run(run)
        if run != project(run["targetID"], run["runID"]):
            raise ValueError("envelope differs from its retained source projection")
    if len({(r["targetID"], r["taskID"]) for r in runs}) != 1:
        raise ValueError("compare runs of one target and task")
    history, records = [], []
    for run in sorted(runs, key=lambda r: r["runID"]):
        key = "Runs/" + run["runID"]
        if history and history[-1]["id"] == key:
            raise ValueError("duplicate run")
        links = []
        if history:
            links.append(history[-1]["id"])
            history[-1]["links"].append(key)
        history.append({
            "id": key, "date": run.get("checkedAt") or run["generatedAt"], "title": run["runID"],
            "status": run["coverage"], "description": run["upstreamOutcome"],
            "fields": [["Task", run["taskID"]], ["Publication", run["publication"]],
                       ["SHA-256", run["artifact"]["sha256"]], *[["Gap", g] for g in run["gaps"]]],
            "urls": [["Upstream artifact", run["artifact"]["uri"]]], "links": links,
        })
        if "checkedAt" in run:
            history[-1]["fields"].append(["Checked at (run)", run["checkedAt"]])
        if "industrial" in run:
            history[-1]["fields"].append(["Industrial acquisition", encode(run["industrial"]).decode().rstrip()])
        for item in run["results"]:
            rid = f"Records/{run['runID']}/{item['itemID']}"
            links.append(rid)
            fields = sorted(item["source"].items())
            if "cyber" in item:
                fields.append(("Native Cyber observation", encode(item["cyber"]).decode().rstrip()))
            if "industrialDetail" in item:
                fields.append(("Industrial observation", encode(item["industrialDetail"]).decode().rstrip()))
            urls = [["Source", item["source"]["uri"]]]
            for ref in item["evidence"]:
                urls.append([f"{ref['role']} · {ref['locator']}", ref["uri"]])
            if "decisionRef" in item:
                urls.append(["Upstream decision", item["decisionRef"]])
            records.append({
                "id": rid, "title": item["title"], "description": item["summary"],
                **({"date": item["observedAt"]} if "observedAt" in item else {}), "status": item["assessment"],
                "fields": [["Kind", item["kind"]], *fields], "urls": urls, "links": [key],
            })
    return {"format": "review-desk/1", "label": runs[0]["targetID"],
            "sections": {"Runs": history, "Records": records}}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("runs", type=Path, nargs="+")
    args = parser.parse_args()
    sys.stdout.buffer.write(encode(collections([decode(p.read_bytes()) for p in args.runs])))
