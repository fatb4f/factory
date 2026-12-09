"""Read-only weekly review of sealed Cyber observations and public reference catalogs."""

import argparse
from datetime import date, datetime, timedelta
import hashlib
import json
from pathlib import Path
import re
import subprocess
from urllib.request import urlopen
from zoneinfo import ZoneInfo

if __package__:
    from . import publish
else:
    import publish

TORONTO = ZoneInfo("America/Toronto")


def window(monday):
    end = date.fromisoformat(monday)
    if end.weekday() or end.isoformat() != monday:
        raise ValueError("expected Monday in YYYY-MM-DD")
    return end - timedelta(days=7), end


def sealed_runs(monday):
    """One verified daily publication stream for both Monday consumers."""
    start, end = window(monday)
    pointer = publish.read_json(publish.POINTER)
    publish.vet(pointer, "#Pointer")
    run = pointer["run_id"]
    while run:
        evidence = publish.read_json(publish.WATCH / "runs" / run / "evidence.json")
        if evidence["run_id"] != run:
            raise ValueError("run identity mismatch")
        files, expected = publish.checked_run(evidence)
        if run == pointer["run_id"] and pointer != expected:
            raise ValueError("latest pointer differs")
        if any(path.read_bytes() != data for path, data in files.items()):
            raise ValueError("invalid sealed publication")
        day = datetime.fromisoformat(evidence["checkedAt"]).astimezone(TORONTO).date()
        if day < start:
            break
        if day < end:
            yield evidence
        run = evidence["previous_run"]


def coverage_gaps(evidence_runs):
    if not evidence_runs:
        return ["No sealed publication in this week. Daily coverage is unknown."]
    return [f"{e['run_id']} {g['source']}/{g['channel']} {g['reason']}"
            for e in evidence_runs for g in e["coverageGaps"]]


def observations(monday):
    evidence_runs = list(sealed_runs(monday))
    return {e["run_id"]: e["items"] for e in evidence_runs}, coverage_gaps(evidence_runs)


def fetch(url):
    with urlopen(url, timeout=45) as response:
        data = response.read(64 * 1024 * 1024 + 1)
    if len(data) > 64 * 1024 * 1024:
        raise ValueError("catalog exceeds read limit")
    return data


def index(kind, raw):
    doc = json.loads(raw)
    ids = {}
    if kind == "misp":
        if doc["type"] != "mitre-attack-pattern":
            raise ValueError("unexpected MISP cluster")
        for entry in doc["values"]:
            key = entry.get("meta", {}).get("external_id")
            if isinstance(key, str) and re.fullmatch(r"T\d{4}(?:\.\d{3})?", key):
                ids.setdefault(key, []).append([entry["uuid"], str(doc["version"])])
    else:
        if doc["type"] != "bundle":
            raise ValueError("expected STIX bundle")
        for entry in doc["objects"]:
            if (entry["type"] != "attack-pattern" or entry.get("spec_version") != "2.1"
                    or entry.get("revoked") or entry.get("x_mitre_deprecated")):
                continue
            for ref in entry.get("external_references", []):
                key = ref.get("external_id", "")
                if ref.get("source_name") == "mitre-attack" and re.fullmatch(r"T\d{4}(?:\.\d{3})?", key):
                    ids.setdefault(key, []).append([entry["id"], entry["modified"]])
    if not ids:
        raise ValueError("no usable ATT&CK references")
    return ids


def catalog(kind, source, repos, revision=None):
    repo, path = source["repo"], source["path"]
    if repos:
        git = ["git", "-C", str(repos / repo.split("/")[1])]
        revision = revision or subprocess.check_output(git + ["rev-parse", "HEAD"], text=True).strip()
        raw = subprocess.check_output(git + ["show", f"{revision}:{path}"], timeout=45)
    else:
        revision = revision or json.loads(fetch(f"https://api.github.com/repos/{repo}/commits/HEAD"))["sha"]
        if not re.fullmatch("[0-9a-f]{40}", revision):
            raise ValueError("invalid revision")
        raw = fetch(f"https://raw.githubusercontent.com/{repo}/{revision}/{path}")
    ids = index(kind, raw)
    return dict(status="read", revision=revision, sha256=hashlib.sha256(raw).hexdigest(),
                records=sum(map(len, ids.values()))), ids


def resolve(review, runs, catalogs):
    if review["runs"] != list(runs):
        raise ValueError("weekly publication set changed")
    resolved = []
    for a in review["assessments"]:
        item = runs[a["run"]][a["item"]]
        fact = item["facts"][a["fact"]]
        if a["stream"] != item["stream"]:
            raise ValueError("wrong stream")
        if fact.get("evidenceKind") in {"policy", "procurement"}:
            raise ValueError("policy and procurement do not establish technical behavior")
        if a["use"] == "documented" and (item["disposition"] == "lead" or fact["basis"] != "primary"
                                        or fact.get("evidenceKind") != "documented-behavior"):
            raise ValueError("documented use requires a primary fact on a non-lead item")
        refs = {}
        if "attackID" in a:
            refs = {k: v[a["attackID"]] for k, v in catalogs.items() if a["attackID"] in v}
            if "stix" not in refs:
                raise ValueError("no active ATT&CK STIX match")
        resolved.append(dict(assessment=a, evidence=fact, catalogReferences=refs))
    return resolved


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["collect", "check"])
    parser.add_argument("value")
    parser.add_argument("--repos", type=Path)
    args = parser.parse_args()
    checking = args.action == "check"
    if checking:
        review = publish.read_json(Path(args.value))
        publish.vet(review, "#WeeklyReview")
    else:
        review = dict(task="projects.cyber-incidents.ttp-review", monday=args.value,
                      sources={}, assessments=[])
    runs, gaps = observations(review["monday"])
    sources = json.loads(subprocess.check_output(["cue", "export", "./" + str(publish.PROFILE),
                                                  "-e", "weeklySources"]))
    catalogs = {}
    for kind in sorted(sources):
        source = sources[kind]
        prior = review["sources"].get(kind, {})
        if checking and prior["status"] == "gap":
            gaps.append(f"{kind}: {prior['reason']}")
            continue
        try:
            receipt, catalogs[kind] = catalog(kind, source, args.repos, prior.get("revision"))
        except (OSError, ValueError, KeyError, TypeError, AttributeError, subprocess.SubprocessError) as exc:
            if checking:
                raise
            receipt = dict(status="gap", reason=f"Catalog acquisition failed ({type(exc).__name__})")
            gaps.append(f"{kind}: {receipt['reason']}")
        if checking and prior != receipt:
            raise ValueError("catalog receipt mismatch")
        review["sources"][kind] = receipt
    if checking:
        if review["gaps"] != gaps:
            raise ValueError("coverage gaps changed")
        output = dict(review=review, findings=resolve(review, runs, catalogs))
    else:
        review.update(runs=list(runs), gaps=gaps)
        publish.vet(review, "#WeeklyReview")
        output = review
    print(json.dumps(output, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
