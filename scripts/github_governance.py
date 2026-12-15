"""Forward the legacy script invocation to the locked governance project."""

import os
from pathlib import Path
import sys

if __name__ == "__main__":
    project = Path(__file__).resolve().parents[1] / "github-governance"
    os.execvp(
        "uv",
        ["uv", "run", "--locked", "--project", str(project), "factory-github-governance", *sys.argv[1:]],
    )
