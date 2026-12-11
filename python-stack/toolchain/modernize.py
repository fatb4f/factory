"""Measure one common-lock modernization cell against a frozen Factory revision."""

import argparse
import json
import os
import re
import shutil
import subprocess
from pathlib import Path

from common import HERE, digest, export, validate, write
from qualify import run_check, unpack


def roots(source):
    result = export("candidateRoots")
    for consumer, suffix in (("ivac", "ivac-regulatory"), ("spaces", "chatgpt-spaces")):
        requirements = source / f"scripts/requirements-{suffix}.txt"
        result[consumer] = []
        for line in requirements.read_text().splitlines():
            if not line.strip() or line.startswith("#"):
                continue
            match = re.fullmatch(r"([\w.-]+(?:\[[\w,-]+\])?)==[\w.]+", line)
            if not match:
                raise ValueError(f"Unsupported consumer requirement: {line}")
            result[consumer].append(match[1])
    return result


def qualify(args):
    root = args.output.resolve()
    root.mkdir(mode=0o700, parents=True, exist_ok=False)
    validate(args.discovery, "#Discovery")
    snapshot = json.loads(args.discovery.read_bytes())
    source = root / "source"
    subprocess.run(
        ["git", "clone", "-q", "--no-checkout", str(HERE.parents[1]), str(source)],
        check=True,
    )
    subprocess.run(
        ["git", "checkout", "-q", "--detach", args.revision], cwd=source, check=True
    )
    revision = subprocess.check_output(
        ["git", "rev-parse", "HEAD"], cwd=source, text=True
    ).strip()
    versions = export("modernMatrix")[args.cell]
    artifacts = {}
    for tool, channel in zip(("cpython", "cue"), versions, strict=True):
        artifacts[tool] = snapshot["artifacts"][channel][tool]
        unpack(artifacts[tool], args.archives, root / tool)
    interpreter = root / "cpython/python/bin/python3"
    envdir = root / "env"
    resolver = shutil.which("uv")
    if not resolver:
        raise ValueError("uv is required for resolution")
    consumers = roots(source)
    write(root / "roots.json", consumers)
    (root / "roots.in").write_text(
        "\n".join(sorted({name for values in consumers.values() for name in values}))
        + "\n"
    )
    env = dict(
        {
            key: value
            for key, value in os.environ.items()
            if not key.startswith(("UV_", "PIP_"))
        },
        PATH=os.pathsep.join(
            [str(envdir / "bin"), str(root / "cue"), os.environ["PATH"]]
        ),
        PYTHONNOUSERSITE="1",
        UV_NO_CONFIG="1",
        UV_NO_PYTHON_DOWNLOADS="1",
        PYTHONDONTWRITEBYTECODE="1",
    )
    env.pop("PYTHONPATH", None)
    checks = {}

    def check(name, commands):
        checks[name] = run_check(commands, source, env, root / f"{name}.log")
        return checks[name]["status"] == "passed"

    lock = root / "common.lock"
    ready = check(
        "prepare",
        [
            [resolver, "venv", "--python", str(interpreter), str(envdir)],
            [
                resolver,
                "pip",
                "compile",
                "--python",
                str(interpreter),
                "--default-index",
                "https://pypi.org/simple",
                "--resolution",
                "highest",
                "--prerelease",
                "disallow",
                "--only-binary",
                ":all:",
                "--exclude-newer",
                snapshot["observedAt"],
                "--generate-hashes",
                "--no-header",
                "--no-annotate",
                "-o",
                str(lock),
                str(root / "roots.in"),
            ],
            [
                resolver,
                "pip",
                "sync",
                "--python",
                str(envdir / "bin/python"),
                "--default-index",
                "https://pypi.org/simple",
                "--only-binary",
                ":all:",
                "--require-hashes",
                str(lock),
            ],
        ],
    )
    converter = (
        subprocess.run(
            ["pdftotext", "-v"], check=True, capture_output=True, text=True
        ).stderr.splitlines()[0]
        if shutil.which("pdftotext")
        else "unavailable"
    )
    if ready:
        for name, cmd in {
            "native": ["bash", "scripts/validate-python-native-bindings.sh"],
            "ivac": ["bash", "scripts/validate-ivac-regulatory-integration.sh"],
            "spaces": [
                "xonsh",
                "--no-rc",
                "-D",
                "SHELL_TYPE=none",
                "scripts/validate-chatgpt-spaces.xsh",
            ],
            "contracts": ["bash", "scripts/validate-contracts.sh"],
            "analytics": ["python", str(HERE / "check_analytics.py")],
            "ibis": ["bash", "scripts/validate-ibis-introspection.sh"],
        }.items():
            check(name, [cmd])
    receipt = {
        "revision": revision,
        "converter": converter,
        "substrate": os.environ.get("ImageVersion", "local-linux"),
        "cell": args.cell,
        "artifacts": artifacts,
        "discovery": digest(args.discovery.read_bytes()),
        "roots": digest((root / "roots.json").read_bytes()),
        "lock": digest(lock.read_bytes()) if lock.exists() else None,
        "resolver": {
            "version": subprocess.check_output(
                [resolver, "--version"], text=True
            ).strip(),
            "digest": digest(Path(resolver).read_bytes()),
        },
        "checks": checks,
    }
    write(root / "measurement.json", receipt)
    return ready and all(c["status"] == "passed" for c in checks.values())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cell", choices=export("modernMatrix"))
    parser.add_argument("revision")
    for field in ("discovery", "archives", "output"):
        parser.add_argument(field, type=Path)
    raise SystemExit(0 if qualify(parser.parse_args()) else 1)
