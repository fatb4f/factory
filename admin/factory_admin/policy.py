"""Validate private JSON without putting it in process arguments or logs."""

import hashlib
import subprocess
import sys

from scripts.contract_io import CONTRACTS, ROOT, encode, load_contract

from .generated import PLATFORM_DIGEST, REQUIRED_FILES


def vet(schema: str, data: object) -> None:
    if schema not in ("#Daily", "#Delivery", "#Admission"):
        raise ValueError("unknown admin schema")
    result = subprocess.run(
        ["cue", "vet", "-c", CONTRACTS, "-d", schema, "json:", "-"],
        cwd=ROOT, input=encode(data), capture_output=True, check=False, timeout=45,
    )
    if result.returncode:
        raise ValueError(f"{schema} validation failed")


def current() -> dict:
    platform = load_contract()["platform"]
    if hashlib.sha256(encode(platform)).hexdigest() != PLATFORM_DIGEST:
        raise ValueError("platform projection differs from CUE")
    return platform


def validate() -> dict[str, str]:
    current()
    for name in REQUIRED_FILES:
        path = ROOT / name
        if path.resolve() != path or not path.is_file():
            raise ValueError("missing or linked required file")
    checks = {
        "contracts": ["cue", "vet", "-c", CONTRACTS, "./admin/contracts/modules"],
        "projection": [sys.executable, "-B", "admin/scripts/project_types.py", "--check"],
        "manifest": [sys.executable, "-B", "python-stack/project_to_toml.py", "check", "admin"],
        "lock": ["uv", "lock", "--project", "admin", "--check", "--offline", "--no-python-downloads"],
    }
    for name, cmd in checks.items():
        if subprocess.run(cmd, cwd=ROOT, capture_output=True, check=False, timeout=60).returncode:
            raise ValueError(f"admin {name} check failed")
    return {name: "passed" for name in checks}
