#!/usr/bin/env python3
"""Qualify organizational retirement without fabricating implementation history."""
from __future__ import annotations

from copy import deepcopy
import json
from pathlib import Path
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
SCHEMA = ROOT / "docs/workstreams/index.cue"


def vet(value: dict) -> bool:
    with tempfile.TemporaryDirectory(prefix="factory-workstream-") as directory:
        path = Path(directory) / "input.json"
        path.write_text(json.dumps(value), encoding="utf-8")
        result = subprocess.run(
            ["cue", "vet", "-c", str(SCHEMA), str(path), "-d", "#Workstream"],
            cwd=ROOT, capture_output=True, text=True, timeout=30, check=False,
        )
        return result.returncode == 0


def main() -> None:
    exported = subprocess.run(
        ["cue", "export", "./docs/workstreams", "-e", "workstreams"],
        cwd=ROOT, capture_output=True, text=True, timeout=30, check=True,
    )
    records = json.loads(exported.stdout)
    for name, record in records.items():
        assert vet(record), f"valid workstream rejected: {name}"
        if record["status"] == "retired":
            assert (ROOT / record["retirement"]["record"]).is_file()

    retired = records["term"]
    assert retired["status"] == "retired"
    assert not (ROOT / "term").exists(), "retired qualification home remains active"
    layout = json.loads(subprocess.run(
        ["cue", "export", ".", "-e", "projectLayout"], cwd=ROOT,
        capture_output=True, text=True, timeout=30, check=True,
    ).stdout)
    assert "term" not in layout["projects"], "retired home remains admitted"

    invalid = []
    missing_record = deepcopy(retired)
    del missing_record["retirement"]
    invalid.append(("retirement without decision record", missing_record))
    for field, value in [
        ("repo", "synthetic/claimed-implementation"),
        ("url", "https://github.com/synthetic/claimed-implementation"),
        ("mergeSHA", "0" * 40),
    ]:
        candidate = deepcopy(retired)
        candidate[field] = value
        invalid.append((f"retirement fabricates {field}", candidate))
    for field, value in [
        ("evidence", ""),
        ("record", "../../private/history.md"),
        ("nativeDisposition", "complete"),
        ("allContentObsolete", True),
    ]:
        candidate = deepcopy(retired)
        candidate["retirement"][field] = value
        invalid.append((f"unsupported retirement {field}", candidate))
    fabricated_merge = deepcopy(retired)
    fabricated_merge["status"] = "merged"
    invalid.append(("withdrawal is not a repository merge", fabricated_merge))
    for name, record in invalid:
        assert not vet(record), f"invalid workstream accepted: {name}"

    print(json.dumps({"positive": len(records), "adversarial": len(invalid)}))


if __name__ == "__main__":
    main()
