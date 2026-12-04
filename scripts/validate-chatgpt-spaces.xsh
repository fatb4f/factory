#!/usr/bin/env xonsh
"""Run the same Spaces validation gate locally and in CI."""
import subprocess
import sys
from pathlib import Path

root = Path(__file__).resolve().parent.parent
domain = root / "projects" / "chatgpt-spaces"
commands = [
    [str(domain / "generate_types.py"), "--check"],
    [str(domain / "spaces.py"), "validate", str(domain / "fixtures" / "projection.json")],
    ["-m", "unittest", "discover", "-s", str(domain / "tests"), "-v"],
]
for arguments in commands:
    code = subprocess.call([sys.executable, *arguments], cwd=root)
    if code:
        sys.exit(code)
