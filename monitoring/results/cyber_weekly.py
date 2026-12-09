"""Project a separately checked native weekly review. No publication or scheduler mutation."""
import argparse
from datetime import datetime
from importlib import import_module
from pathlib import Path
import subprocess
import sys

from .cyber import sealed_bundles

from .project import ROOT, cue_export, decode, encode


def qualify(path: Path, repos: Path | None):
    command = [sys.executable, "projects/cyber-incidents/upstream-monitor/ttp.py", "check", str(path.resolve())]
    if repos is not None:
        command.extend(["--repos", str(repos.resolve())])
    findings = decode(subprocess.check_output(command, cwd=ROOT))
    review = findings["review"]
    native = import_module("projects.cyber-incidents.upstream-monitor.ttp")
    start, end = native.window(review["monday"])
    selected = {}
    for bundle in sealed_bundles():
        evidence = bundle["evidence"]
        day = datetime.fromisoformat(evidence["checkedAt"]).astimezone(native.TORONTO).date()
        if day < start:
            break
        if day < end:
            selected[evidence["run_id"]] = bundle
    if list(selected) != review["runs"]:
        raise ValueError("weekly review differs from committed daily history")
    expected_gaps = native.coverage_gaps([bundle["evidence"] for bundle in selected.values()])
    expected_gaps.extend(f"{kind}: {review['sources'][kind]['reason']}" for kind in sorted(review["sources"])
                         if review["sources"][kind]["status"] == "gap")
    if expected_gaps != review["gaps"]:
        raise ValueError("weekly coverage gaps differ from committed daily evidence")
    for finding in findings["findings"]:
        assessment = finding["assessment"]
        bundle = selected[assessment["run"]]
        item = bundle["evidence"]["items"][assessment["item"]]
        if item["stream"] != assessment["stream"] or item["facts"][assessment["fact"]] != finding["evidence"]:
            raise ValueError("weekly assessment differs from its sealed fact")
        finding["jurisdiction"] = item["jurisdiction"]
        finding["sealedEvidenceURI"] = bundle["evidenceURI"]
    projection = cue_export("#CyberWeeklyReview", findings)
    if any(projection[key] != value for key, value in findings.items()):
        raise ValueError("incomplete native weekly review")
    return projection["qualification"]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("review", type=Path)
    parser.add_argument("--repos", type=Path, help="local versioned copies of native reference catalogs")
    args = parser.parse_args()
    sys.stdout.buffer.write(encode(qualify(args.review, args.repos)))
