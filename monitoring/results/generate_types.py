"""Generate stdlib transport types for an already CUE-validated run."""

import argparse
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from spaces.generate_types import canonicalize


def generate():
    schema = subprocess.check_output(
        ["cue", "def", "./monitoring/results", "-e", "#RunFields", "--out", "jsonschema"],
        cwd=ROOT,
    )
    return subprocess.check_output(
        [sys.executable, "-m", "datamodel_code_generator", "--input-file-type", "jsonschema",
         "--output-model-type", "typing.TypedDict", "--class-name", "Run",
         "--target-python-version", "3.15", "--disable-timestamp", "--use-union-operator",
         "--use-standard-collections", "--no-treat-dot-as-module", "--fail-on-multi-module-stdout",
         "--formatters", "black", "isort"],
        input=json.dumps(canonicalize(json.loads(schema)), sort_keys=True).encode(),
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    path = Path(__file__).with_name("models.py")
    expected = generate()
    if args.check:
        if path.read_bytes() != expected:
            parser.exit(1, "generated Monitoring types differ\n")
    else:
        path.write_bytes(expected)
