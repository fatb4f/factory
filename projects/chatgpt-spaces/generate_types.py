"""Deterministically project the CUE wire contract to JSON Schema and Pydantic."""

import argparse
import json
import subprocess
import sys
import tempfile
from pathlib import Path
from urllib.parse import unquote

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
CONTRACT = "./contracts/projects/chatgpt-spaces"
SCHEMA_FILENAME = "spaces.schema.json"


def canonicalize(node):
    """Normalize CUE's definition references for downstream code generators."""
    if isinstance(node, list):
        return [canonicalize(item) for item in node]
    if not isinstance(node, dict):
        return node
    result = {key: canonicalize(value) for key, value in node.items()}
    if "$defs" in result:
        result["$defs"] = {
            key.removeprefix("#"): value for key, value in result["$defs"].items()
        }
    ref = result.get("$ref", "")
    if ref.startswith("#/$defs/"):
        result["$ref"] = "#/$defs/" + unquote(
            ref.removeprefix("#/$defs/")
        ).removeprefix("#")
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--check", action="store_true", help="fail if generated files drifted"
    )
    args = parser.parse_args()
    raw = subprocess.check_output(
        ["cue", "def", CONTRACT, "-e", "#Wire", "--out", "jsonschema"], cwd=ROOT
    )
    schema = json.dumps(canonicalize(json.loads(raw)), indent=2, sort_keys=True) + "\n"
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / SCHEMA_FILENAME
        path.write_text(schema, encoding="utf-8")
        models = subprocess.check_output(
            [
                sys.executable,
                "-m",
                "datamodel_code_generator",
                "--input",
                str(path),
                "--input-file-type",
                "jsonschema",
                "--output-model-type",
                "pydantic_v2.BaseModel",
                "--class-name",
                "Wire",
                "--disable-timestamp",
                "--use-union-operator",
                "--use-annotated",
                "--snake-case-field",
                "--target-python-version",
                "3.12",
                "--collapse-root-models",
            ],
            text=True,
        )
    models = (
        "# Generated from contracts/projects/chatgpt-spaces/contract.cue. Do not edit.\n"
        + models
    )
    drift = []
    for name, content in ((SCHEMA_FILENAME, schema), ("models.py", models)):
        path = HERE / "generated" / name
        if args.check:
            if not path.exists() or path.read_text(encoding="utf-8") != content:
                drift.append(name)
        else:
            path.write_text(content, encoding="utf-8")
    if drift:
        parser.exit(1, "generated files drifted: " + ", ".join(drift) + "\n")


if __name__ == "__main__":
    main()
