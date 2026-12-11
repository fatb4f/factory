"""Generate a disposable Pydantic representation using a consumer-provided generator."""

import argparse
import subprocess
import sys
import tempfile
from pathlib import Path

from common import HERE


def generate(destination):
    with tempfile.TemporaryDirectory() as scratch:
        schema = Path(scratch) / "toolchain.schema.json"
        schema.write_bytes(
            subprocess.check_output(
                ["cue", "export", ".", "-e", "#Manifest", "--out", "jsonschema"],
                cwd=HERE,
            )
        )
        subprocess.run(
            [
                sys.executable,
                "-m",
                "datamodel_code_generator",
                "--input",
                str(schema),
                "--input-file-type",
                "jsonschema",
                "--output-model-type",
                "pydantic_v2.BaseModel",
                "--class-name",
                "Manifest",
                "--disable-timestamp",
                "--extra-fields",
                "forbid",
                "--output",
                str(destination),
            ],
            check=True,
        )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    generate(parser.parse_args().output)
