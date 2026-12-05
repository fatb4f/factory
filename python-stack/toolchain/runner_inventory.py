"""Collect public hosted-runner provenance beside the candidate receipt."""

import argparse
import json
import os
import re
from pathlib import Path

from common import HERE, digest, validate, write


def record(directory):
    measurement = json.loads((directory / "measurement.json").read_bytes())
    workflow = HERE.parents[1] / ".github/workflows/toolchain-candidates.yml"
    actions = dict(re.findall(r"uses: ([\w/-]+)@([0-9a-f]{40})", workflow.read_text()))
    path = directory / "runner-inventory.json"
    write(
        path,
        {
            "image": {"ubuntu24": "ubuntu-24.04"}[os.environ["ImageOS"]],
            "imageVersion": os.environ["ImageVersion"],
            "actions": {
                name: actions[name]
                for name in (
                    "actions/checkout",
                    "actions/setup-python",
                    "cue-lang/setup-cue",
                )
            },
            "uvVersion": measurement["resolver"]["version"],
            "popplerVersion": measurement["converter"],
            "measurement": digest((directory / "measurement.json").read_bytes()),
            "runId": os.environ["GITHUB_RUN_ID"],
            "attempt": os.environ["GITHUB_RUN_ATTEMPT"],
            "packages": digest((directory / "runner-packages.tsv").read_bytes()),
        },
    )
    validate(path, "#ModernRunner")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    record(parser.parse_args().directory)
