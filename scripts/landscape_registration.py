"""Reconcile a public review request against CUE-selected OSS coverage."""

import argparse
import json
from pathlib import Path
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
COVERAGE = ROOT / "monitoring/oss-landscapes"
PROFILE = "contracts/workers/upstream-monitor/profiles_oss_landscapes/contract.cue"


def inspect_folders(coverage=COVERAGE):
    for path in (coverage.parent, coverage):
        if path.is_symlink() or not path.is_dir():
            raise ValueError(f"invalid coverage directory: {path}")
    folders = set()
    for scope in coverage.iterdir():
        if scope.is_symlink():
            raise ValueError(f"symlink in coverage: {scope}")
        if scope.is_dir():
            record = scope / "registration.json"
            if record.is_symlink() or not record.is_file():
                raise ValueError(f"missing or unsafe registration: {scope}")
            folders.add(scope.name)
    return folders


def acquire_schedule(root=ROOT):
    coverage = root / "monitoring/oss-landscapes"
    folders = inspect_folders(coverage)
    plan = json.loads(subprocess.check_output(
        ["cue", "export", ".", "-e", "landscapeSchedule"], cwd=root,
    ))
    if folders != set(plan["landscapes"]):
        raise ValueError("scope directories and task coverage disagree")
    for key, entry in plan["landscapes"].items():
        record = coverage / key / "registration.json"
        if json.loads(record.read_text(encoding="utf-8")) != entry:
            raise ValueError(f"registration differs from task input: {key}")
    return plan


def reconcile(plan, key, title, request, sources):
    records = plan["landscapes"]
    current = records.get(key)
    if current and current["title"] != title:
        raise ValueError("scope ID already has a different title")
    entry = {
        "id": key, "title": title,
        "requests": list(dict.fromkeys([*(current or {}).get("requests", []), request])),
        "sources": list(dict.fromkeys([*(current or {}).get("sources", []), *sources])),
    }
    candidate = {**plan, "landscapes": {**records, key: entry}}
    # Validate every identifier and global collision before constructing a path.
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "candidate.json"
        path.write_text(json.dumps(candidate), encoding="utf-8")
        subprocess.run(["cue", "vet", "-c", str(path), PROFILE, "-d", "#Schedule"],
                       cwd=ROOT, check=True)
    return entry


def register(key, title, request, sources):
    plan = acquire_schedule()
    entry = reconcile(plan, key, title, request, sources)
    previous = plan["landscapes"].get(key)
    folder = COVERAGE / key
    path = folder / "registration.json"
    if previous != entry:
        if previous is None:
            folder.mkdir()
        elif json.loads(path.read_text(encoding="utf-8")) != previous:
            raise ValueError("registration changed during reconciliation")
        with tempfile.NamedTemporaryFile(dir=folder, mode="w", encoding="utf-8",
                                         delete=False) as temp:
            temp.write(json.dumps(entry, indent=2) + "\n")
        Path(temp.name).replace(path)
    subprocess.run(["python3", "scripts/project_monitoring_catalog.py"], cwd=ROOT, check=True)
    if acquire_schedule()["landscapes"].get(key) != entry:
        raise ValueError("request absent from exported schedule")
    return path.relative_to(ROOT)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("id")
    parser.add_argument("--title", required=True)
    parser.add_argument("--request", required=True, help="stable public request slug")
    parser.add_argument("--source", action="append", default=[], help="repeat for each primary source")
    args = parser.parse_args()
    try:
        print(register(args.id, args.title, args.request, args.source))
    except (ValueError, OSError, subprocess.CalledProcessError) as exc:
        parser.exit(1, f"Registration incomplete: {exc}\n")
