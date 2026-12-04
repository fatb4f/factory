"""Factory ChatGPT Spaces R0. All commands are local and never write to Space."""

from __future__ import annotations

import argparse
import json
import subprocess
import tempfile
from datetime import date
from pathlib import Path

from pydantic import ValidationError

from adapters import SpacesPlanAdapter, project
from generated.models import CapabilityProbe, PageState, Projection

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
CONTRACT = "contracts/projects/chatgpt-spaces/contract.cue"


def cue(*args: str) -> str:
    result = subprocess.run(
        ["cue", *args], cwd=ROOT, capture_output=True, text=True, timeout=30
    )
    if result.returncode:
        raise ValueError(f"CUE {args[0]} failed: {result.stderr.strip()}")
    return result.stdout


def _unique_pairs(pairs):
    value = {}
    for key, item in pairs:
        if key in value:
            raise ValueError(f"duplicate JSON key: {key}")
        value[key] = item
    return value


def load(path: Path, model):
    # Vet the same document that Pydantic sees, even if the original file changes.
    raw = path.read_text(encoding="utf-8")
    json.loads(raw, object_pairs_hook=_unique_pairs)
    with tempfile.TemporaryDirectory() as work:
        data = Path(work) / "input.json"
        data.write_text(raw, encoding="utf-8")
        cue("vet", "-c", str(data), CONTRACT, "-d", "#" + model.__name__)
    return model.model_validate_json(raw)


def discover(probe: CapabilityProbe | None) -> dict:
    records = json.loads(cue("export", CONTRACT, "-e", "capabilities"))
    if probe is not None:
        date.fromisoformat(probe.checked_on)
    return {
        "capabilities": records,
        "readProbe": probe.model_dump(mode="json", by_alias=True) if probe else None,
        "liveTransport": "not-configured",
        "writeQualification": "not-run",
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    validate = commands.add_parser("validate", help="validate CUE and projected inputs")
    validate.add_argument("spec", type=Path)
    for command in ["project", "reconcile"]:
        action = commands.add_parser(command)
        action.add_argument("spec", type=Path)
        action.add_argument("--checkout", type=Path, required=True)
        if command == "reconcile":
            action.add_argument("--baseline", type=Path, required=True)
            action.add_argument("--observed", type=Path, required=True)
    capabilities = commands.add_parser(
        "discover", help="report static evidence and optional read probe"
    )
    capabilities.add_argument("--probe", type=Path)
    args = parser.parse_args()
    try:
        if args.command == "discover":
            result = discover(load(args.probe, CapabilityProbe) if args.probe else None)
        else:
            spec = load(args.spec, Projection)
            if args.command == "validate":
                result = {"status": "valid"}
            else:
                handoff = project(spec, args.checkout)
                result = handoff
                if args.command == "reconcile":
                    result = SpacesPlanAdapter.plan(
                        spec,
                        handoff,
                        load(args.baseline, PageState),
                        load(args.observed, PageState),
                    )
    except (OSError, ValueError, ValidationError, subprocess.TimeoutExpired) as error:
        parser.exit(2, f"{error}\n")
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return int(result.get("status") == "conflict")


if __name__ == "__main__":
    raise SystemExit(main())
