#!/usr/bin/env python3
"""Concretely qualify tracker fixtures and conditional acceptance boundaries."""
from copy import deepcopy
import json
from pathlib import Path
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
CONTRACTS = sorted(str(path) for path in (ROOT / "contracts/state").glob("*.cue"))


def cue(*args):
    return subprocess.run(
        ["cue", *args], cwd=ROOT, capture_output=True, text=True, timeout=30,
        check=False,
    )


def main():
    positives = 0
    negatives = 0
    fixtures = {}
    for name in ["engineeringIssue", "engineeringProjection", "evidenceIssue", "evidenceProjection"]:
        result = cue("export", "./state/fixtures:statefixtures", "-e", name)
        if result.returncode:
            raise AssertionError(f"concrete fixture {name} failed:\n{result.stderr}")
        fixtures[name] = json.loads(result.stdout)
        positives += 1

    base = fixtures["engineeringIssue"]
    cases = []
    for state in ["pending", "satisfied", "waived"]:
        value = deepcopy(base)
        value["acceptance"][0]["state"] = state
        if state == "waived":
            value["acceptance"][0]["reason"] = "Synthetic waiver rationale."
        cases.append((f"valid {state}", value, True))

    for name, changes in [
        ("waiver without reason", {"state": "waived"}),
        ("waiver with empty reason", {"state": "waived", "reason": ""}),
        ("unknown acceptance field", {"unexpected": True}),
        ("reason on non-waived criterion", {"reason": "Not a waiver."}),
        ("unsupported acceptance state", {"state": "done"}),
    ]:
        value = deepcopy(base)
        value["acceptance"][0].update(changes)
        cases.append((name, value, False))
    wrong_key = deepcopy(base)
    wrong_key["key"] = "engineering:contract:other:qualification:synthetic-check"
    cases.append(("incorrect stable key", wrong_key, False))

    with tempfile.TemporaryDirectory(prefix="factory-tracker-check-") as tmp:
        path = Path(tmp) / "issue.json"
        for name, value, accepted in cases:
            path.write_text(json.dumps(value), encoding="utf-8")
            result = cue("vet", "-c", str(path), *CONTRACTS, "-d", "#EngineeringWorkIssue")
            if (result.returncode == 0) != accepted:
                raise AssertionError(f"unexpected tracker result for {name}:\n{result.stderr}")
            if accepted:
                positives += 1
            else:
                negatives += 1

    print(f"tracker: {positives} concrete positive and {negatives} adversarial cases passed")


if __name__ == "__main__":
    main()
