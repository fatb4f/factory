"""Print private inventory for an unpacked Linux validation cell."""

import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path

from common import digest, encode

TOOLS = {
    "git": "--version",
    "jq": "--version",
    "bash": "--version",
    "sha256sum": "--version",
    "uv": "--version",
    "pdftotext": "-v",
    "systemctl": "--version",
    "s6-svscan": None,
    "s6-rc": None,
    "xonsh": "--version",
    "java": "-version",
}


def inventory(cell):
    manifest = json.loads((cell / "manifest.json").read_bytes())
    installed = {}
    for key, rel in [("cpython", "cpython/python/bin/python3"), ("cue", "cue/cue")]:
        exe = (cell / rel).resolve(strict=True)
        installed[key] = {
            "artifact": manifest[key],
            "location": str(exe),
            "installer": "verified archive extraction",
            "executableDigest": digest(exe.read_bytes()),
        }
    capabilities = {}
    for name, flag in TOOLS.items():
        exe = shutil.which(name)
        if exe is None:
            capabilities[name] = {"discovery": "unresolved-on-path"}
            continue
        path = Path(exe).resolve()
        record = {"location": str(path), "digest": digest(path.read_bytes())}
        if flag:
            result = subprocess.run(
                [exe, flag], check=False, capture_output=True, text=True, timeout=15
            )
            record["versionOutput"] = (result.stdout + result.stderr).splitlines()[:1]
        capabilities[name] = record
    return {"installed": installed, "capabilities": capabilities}


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("cell", type=Path)
    sys.stdout.buffer.write(encode(inventory(p.parse_args().cell)))
