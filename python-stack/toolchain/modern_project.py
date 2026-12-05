"""Project a reviewed full-modernization selection, retaining its rollback identity."""

import argparse
import json
from pathlib import Path

from common import digest, encode, export, validate


def bound(path, expected):
    data = path.read_bytes()
    if digest(data) != expected:
        raise ValueError(f"{path.name}: reviewed digest mismatch")
    return data


def project(root, review_path):
    validate(review_path, "#ModernReview")
    review = json.loads(review_path.read_bytes())
    discovery_path = root / "discovery.json"
    validate(discovery_path, "#Discovery")
    artifacts = json.loads(bound(discovery_path, review["discovery"]))["artifacts"]
    previous = root / "previous-selection.json"
    validate(previous, "#Selection")
    rollback = json.loads(bound(previous, review["previousSelection"]))["active"]
    bound(root / "previous-manifest.json", rollback)
    runner = root / "runner-inventory.json"
    validate(runner, "#ModernRunner")
    inventory = json.loads(bound(runner, review["runnerInventory"]))
    bound(root / "runner-packages.tsv", inventory["packages"])
    if review["hostedRun"].split("/")[-3] != inventory["runId"]:
        raise ValueError("Hosted run differs from runner provenance")
    acceptance = root / "consumer-acceptance.json"
    validate(acceptance, "#ConsumerAcceptance")
    acceptance = json.loads(bound(acceptance, review["consumerAcceptance"]))
    reviewed_roots = None
    for cell, channels in export("modernMatrix").items():
        directory = root / cell
        receipt = directory / "measurement.json"
        validate(receipt, "#ModernMeasurement")
        data = json.loads(bound(receipt, review["receipts"][cell]))
        expected = {
            k: artifacts[c][k]
            for k, c in zip(("cpython", "cue"), channels, strict=True)
        }
        if (
            data["cell"] != cell
            or data["revision"] != review["revision"]
            or data["artifacts"] != expected
            or data["discovery"] != review["discovery"]
        ):
            raise ValueError(f"{cell}: matrix inputs differ from review")
        for name, check in data["checks"].items():
            bound(directory / (name + ".log"), check["evidence"])
        bound(directory / "roots.json", data["roots"])
        if reviewed_roots is not None and data["roots"] != reviewed_roots:
            raise ValueError("Matrix has inconsistent consumer roots")
        reviewed_roots = data["roots"]
        if data["lock"]:
            bound(directory / "common.lock", data["lock"])
        if cell == "full":
            if not all(
                check["status"] == "passed" for check in data["checks"].values()
            ):
                raise ValueError("Full candidate failed qualification")
            if (
                data["substrate"] == "local-linux"
                or data["substrate"] != inventory["imageVersion"]
                or data["converter"] != inventory["popplerVersion"]
                or data["resolver"]["version"] != inventory["uvVersion"]
            ):
                raise ValueError(
                    "Full candidate differs from reviewed hosted inventory"
                )
            if inventory["measurement"] != review["receipts"]["full"]:
                raise ValueError("Runner inventory differs from reviewed measurement")
            if (
                acceptance["receipt"] != review["receipts"]["full"]
                or acceptance["hostedRun"] != review["hostedRun"]
            ):
                raise ValueError(
                    "Consumer acceptance differs from reviewed full candidate"
                )
            for owner, evidence in acceptance["evidence"].items():
                record = root / "acceptance" / (owner + ".json")
                validate(record, "#OwnerAcceptance")
                document = json.loads(bound(record, evidence))
                if (
                    document["owner"] != owner
                    or document["receipt"] != acceptance["receipt"]
                    or document["hostedRun"] != acceptance["hostedRun"]
                ):
                    raise ValueError(f"{owner}: acceptance does not match the review")
            selection = {
                "revision": data["revision"],
                "environment": expected,
                "lock": data["lock"],
                "receipt": review["receipts"]["full"],
                "rollback": rollback,
                "review": digest(review_path.read_bytes()),
            }
    return selection


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("matrix", type=Path)
    parser.add_argument("review", type=Path)
    args = parser.parse_args()
    print(encode(project(args.matrix, args.review)).decode(), end="")
