"""Read the public CUE contract. Never resolve executable paths from input data."""

import json
from pathlib import Path
import subprocess
from typing import Literal

ROOT = Path(__file__).resolve().parents[2]
CONTRACTS = "./admin/contracts"
EXPRESSION = "contract"


def encode(value: object) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def unique(items: list[tuple[str, object]]) -> dict:
    result = dict(items)
    if len(result) != len(items):
        raise ValueError("duplicate JSON key")
    return result


def export(field: Literal["", "manifest", "model", "inputs.weaver"] = "") -> bytes:
    """Project only the plan, two registry files or the Weaver input pin."""
    if field not in ("", "manifest", "model", "inputs.weaver"):
        raise ValueError("unsupported contract field")
    expression = EXPRESSION if not field else f"{EXPRESSION}.observability.{field}"
    fmt = "yaml" if field in ("manifest", "model") else "json"
    return subprocess.check_output(
        ["cue", "export", CONTRACTS, "-e", expression, "--out", fmt], cwd=ROOT, timeout=45
    )


def load_contract() -> dict:
    return json.loads(export(), object_pairs_hook=unique)


def verify_serialized(payload: bytes) -> dict:
    """Check a complete JSON snapshot against the active CUE policy.

    CUE unification can supply a missing constant. Exact comparison also checks
    presence, preserves list order and distinguishes JSON booleans from integers.
    """
    supplied = json.loads(payload, object_pairs_hook=unique)
    expected = load_contract()
    if encode(supplied) != encode(expected):
        raise ValueError("serialized plan differs from current CUE contract")
    return expected
