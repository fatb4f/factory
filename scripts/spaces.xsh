#!/usr/bin/env xonsh
"""Dispatch Factory Spaces commands with the current Python environment."""
from pathlib import Path
import subprocess
import sys

root = Path(__file__).resolve().parent.parent
domain = root / "projects" / "chatgpt-spaces"
args = $ARGS[1:]
if args[:1] == ["generate"]:
    command = [str(domain / "generate_types.py"), *args[1:]]
elif args == ["test"]:
    command = ["-m", "unittest", "discover", "-s", str(domain / "tests"), "-v"]
else:
    command = [str(domain / "spaces.py"), *args]
raise SystemExit(subprocess.call([sys.executable, *command]))
