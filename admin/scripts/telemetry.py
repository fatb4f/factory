"""Aggregate finite CUE dimensions and verify their registry with a local Weaver archive."""

from __future__ import annotations

import argparse
from collections import Counter
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import subprocess
import tarfile
from tempfile import TemporaryDirectory
from typing import get_args

from generated import Capability, Disposition

ADMIN = Path(__file__).resolve().parents[1]
CAPABILITIES = get_args(Capability)
DISPOSITIONS = get_args(Disposition)


def metrics(dispositions: list[tuple[Capability, Disposition]]) -> dict:
    """Count only observed pairs. Never pass through caller-supplied metadata."""
    counts: Counter[tuple[str, str]] = Counter()
    for pair in dispositions:
        if (type(pair) is not tuple or len(pair) != 2
                or any(type(value) is not str for value in pair)
                or pair[0] not in CAPABILITIES or pair[1] not in DISPOSITIONS):
            raise ValueError("Invalid admin telemetry dimensions")
        counts[pair] += 1
    return {
        "name": "factory.admin.reconciliation.comparisons",
        "unit": "{comparison}",
        "points": [
            {
                "attributes": {
                    "factory.admin.capability": capability,
                    "factory.admin.disposition": disposition,
                },
                "value": count,
            }
            for (capability, disposition), count in sorted(counts.items())
        ],
    }


def _export(field: str, fmt: str) -> bytes:
    return subprocess.check_output(
        ["cue", "export", ".", "-e", f"telemetry.{field}", "--out", fmt], cwd=ADMIN
    )


def export_registry(directory: Path) -> None:
    """Use a fresh directory to exclude stale registry fragments."""
    manifest = _export("manifest", "yaml")
    model = _export("model", "yaml")
    directory.mkdir()
    (directory / "manifest.yaml").write_bytes(manifest)
    (directory / "admin.yaml").write_bytes(model)


def check_registry(archive: Path) -> None:
    """Verify the pinned archive before extracting just its executable."""
    pin = json.loads(_export("inputs.weaver", "json"))
    payload = archive.read_bytes()
    if "sha256:" + sha256(payload).hexdigest() != pin["digest"]:
        raise ValueError("Unexpected Weaver archive digest")
    with TemporaryDirectory() as tmp:
        root = Path(tmp)
        export_registry(root / "model")
        # Disable discovery of an unrelated ancestor's registry or policies.
        (root / ".weaver.toml").touch()
        binary = root / "weaver"
        with tarfile.open(fileobj=BytesIO(payload), mode="r:xz") as bundle:
            member = bundle.getmember(pin["archive"].removesuffix(".tar.xz") + "/weaver")
            if not member.isfile():
                raise ValueError("Expected a regular Weaver binary")
            with bundle.extractfile(member) as stream:
                binary.write_bytes(stream.read())
        binary.chmod(0o700)
        subprocess.run(
            [binary, "registry", "check", "--future", "-r", "model", "--config", ".weaver.toml"],
            cwd=root, check=True,
        )


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    actions = cli.add_subparsers(required=True)
    export = actions.add_parser("export", help="Write the local registry to a new directory")
    export.add_argument("path", type=Path, metavar="DIRECTORY")
    export.set_defaults(action=export_registry)
    check = actions.add_parser("check", help="Check the registry using the pinned local archive")
    check.add_argument("path", type=Path, metavar="WEAVER_TAR_XZ")
    check.set_defaults(action=check_registry)
    args = cli.parse_args()
    args.action(args.path)
