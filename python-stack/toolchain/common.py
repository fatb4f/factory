"""Canonical serialization and CUE projections for toolchain evidence."""

import hashlib
import json
import subprocess
from pathlib import Path

HERE = Path(__file__).resolve().parent


def encode(value):
    return (
        json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n"
    ).encode()


def digest(data):
    return "sha256:" + hashlib.sha256(data).hexdigest()


def write(path, value):
    path.write_bytes(encode(value))


def export(expression):
    return json.loads(
        subprocess.check_output(["cue", "export", ".", "-e", expression], cwd=HERE)
    )


def validate(path, definition):
    subprocess.run(
        ["cue", "vet", "-c", ".", str(path.resolve()), "-d", definition],
        cwd=HERE,
        check=True,
    )
