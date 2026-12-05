"""Verify reviewed evidence and emit a deterministic selection or rollback projection."""

import argparse
import json
from pathlib import Path

from common import digest, encode, export, validate


def project(root, review_path):
    validate(review_path, "#Review")
    review = json.loads(review_path.read_bytes())
    discovery_path = root / "discovery.json"
    validate(discovery_path, "#Discovery")
    if digest(discovery_path.read_bytes()) != review["discovery"]:
        raise ValueError("reviewed discovery mismatch")
    artifacts = json.loads(discovery_path.read_bytes())["artifacts"]
    cells = export("matrix")
    manifests = {}
    required_checks = set(export("checks"))
    for cell in cells:
        directory = root / cell
        manifest_path = directory / "manifest.json"
        receipt_path = directory / "receipt.json"
        validate(manifest_path, "#Manifest")
        validate(receipt_path, "#Receipt")
        manifest = json.loads(manifest_path.read_bytes())
        receipt = json.loads(receipt_path.read_bytes())
        if (
            digest(receipt_path.read_bytes()) != review["receipts"][cell]
            or digest(manifest_path.read_bytes()) != receipt["manifest"]
            or manifest["revision"] != review["revision"]
        ):
            raise ValueError(f"{cell}: receipt, review or revision mismatch")
        for tool, channel in zip(("cpython", "cue"), cells[cell], strict=True):
            if manifest[tool] != artifacts[channel][tool]:
                raise ValueError(f"{cell}: artifact differs from reviewed discovery")
        if set(receipt["checks"]) != required_checks:
            raise ValueError(f"{cell}: unexpected check set")
        for name, check in receipt["checks"].items():
            if (
                check["status"] != "passed"
                or digest((directory / f"{name}.log").read_bytes()) != check["evidence"]
            ):
                raise ValueError(f"{cell}: missing or failed evidence for {name}")
        raw_inventory = directory / "runner-inventory.json"
        validate(raw_inventory, "#RunnerInventory")
        if digest(raw_inventory.read_bytes()) != manifest["inputs"]["runner-inventory"]:
            raise ValueError(f"{cell}: runner inventory mismatch")
        for consumer, filename in [
            ("ivac", "ivac-regulatory"),
            ("spaces", "chatgpt-spaces"),
        ]:
            for key, path in [
                (consumer + "-lock", directory / f"{consumer}.lock"),
                (
                    consumer,
                    directory / "source/scripts" / f"requirements-{filename}.txt",
                ),
            ]:
                if digest(path.read_bytes()) != manifest["inputs"][key]:
                    raise ValueError(f"{cell}: {key} mismatch")
        manifests[cell] = manifest
    baseline, combined = manifests["baseline"], manifests["combined"]
    for cell, (py, _) in cells.items():
        m = manifests[cell]
        expected_python = combined if py == "candidate" else baseline
        if (
            m["inputs"] != expected_python["inputs"]
            or any(
                m["inputs"][name] != baseline["inputs"][name]
                for name in ("ivac", "spaces")
            )
            or m["substrate"] != baseline["substrate"]
            or m["inputs"]["runner-inventory"] != baseline["inputs"]["runner-inventory"]
        ):
            raise ValueError(f"{cell}: mixed matrix inputs")
    return {
        "ci": {
            "python": combined["cpython"]["version"],
            "cue": combined["cue"]["version"],
        },
        "environment": [combined["cpython"], combined["cue"]],
        "release": {
            "toolchain": digest((root / "combined/manifest.json").read_bytes()),
            "revision": review["revision"],
        },
    }


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("matrix", type=Path)
    p.add_argument("review", type=Path)
    args = p.parse_args()
    print(encode(project(args.matrix, args.review)).decode(), end="")
