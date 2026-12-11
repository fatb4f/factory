"""Run one frozen Linux contract-validation matrix cell in a private directory."""

import argparse
import json
import os
import subprocess
import sys
import tarfile
import time
from pathlib import Path

from common import HERE, digest, export, validate, write


def run_check(commands, cwd, env, log):
    start = time.monotonic_ns()
    peak = 0
    outcome = "passed"
    with log.open("wb") as out:
        for argv in commands:
            try:
                proc = subprocess.Popen(
                    argv, cwd=cwd, env=env, stdout=out, stderr=subprocess.STDOUT
                )
            except OSError as exc:
                out.write(str(exc).encode())
                outcome = "blocked"
                break
            _, status, usage = os.wait4(proc.pid, 0)
            proc.returncode = os.waitstatus_to_exitcode(status)
            peak = max(peak, usage.ru_maxrss)
            if proc.returncode:
                outcome = "failed"
                break
    return {
        "status": outcome,
        "durationNs": time.monotonic_ns() - start,
        "peakRssKiB": peak,
        "evidence": digest(log.read_bytes()),
    }


def unpack(artifact, archives, dest):
    archive = archives / artifact["source"].split("/")[-1]
    if digest(archive.read_bytes()) != artifact["digest"]:
        raise ValueError(f"archive checksum mismatch for {archive.name}")
    with tarfile.open(archive) as tar:
        tar.extractall(dest, filter="data")


def qualify(args):
    root = args.output.resolve()
    root.mkdir(mode=0o700, parents=True, exist_ok=False)
    validate(args.discovery, "#Discovery")
    artifacts = json.loads(args.discovery.read_bytes())["artifacts"]
    py, cue = export("matrix")[args.cell]
    manifest = {
        "revision": args.revision,
        "cpython": artifacts[py]["cpython"],
        "cue": artifacts[cue]["cue"],
        "substrate": os.environ.get("ImageVersion", "local-linux"),
        "inputs": {},
    }
    write(root / "manifest.json", manifest)
    validate(root / "manifest.json", "#Manifest")
    work = root / "source"
    subprocess.run(
        ["git", "clone", "-q", "--no-checkout", str(HERE.parents[1]), str(work)],
        check=True,
    )
    subprocess.run(
        ["git", "checkout", "-q", "--detach", args.revision], cwd=work, check=True
    )
    for tool in ("cpython", "cue"):
        unpack(manifest[tool], args.archives, root / tool)
    python = root / "cpython/python/bin/python3"
    prefix = [str(root / "cue"), str(python.parent)]
    env = dict(
        os.environ,
        PATH=os.pathsep.join(prefix + [os.environ["PATH"]]),
        PYTHONNOUSERSITE="1",
        UV_NO_CONFIG="1",
        UV_NO_PYTHON_DOWNLOADS="1",
        PYTHONDONTWRITEBYTECODE="1",
    )
    env.pop("PYTHONPATH", None)
    checks = {}
    # Separate environments preserve the different Pydantic requirements.
    for name, filename, command in [
        (
            "ivac",
            "ivac-regulatory",
            ["bash", "scripts/validate-ivac-regulatory-integration.sh"],
        ),
        (
            "spaces",
            "chatgpt-spaces",
            [
                "xonsh",
                "--no-rc",
                "-D",
                "SHELL_TYPE=none",
                "scripts/validate-chatgpt-spaces.xsh",
            ],
        ),
    ]:
        req = work / f"scripts/requirements-{filename}.txt"
        lock = root / f"{name}.lock"
        venv = root / f"{name}-env"
        child = dict(env, PATH=str(venv / "bin") + os.pathsep + env["PATH"])
        manifest["inputs"][name] = digest(req.read_bytes())
        commands = [
            ["uv", "venv", "--python", str(python), str(venv)],
            [
                "uv",
                "pip",
                "compile",
                "--only-binary",
                ":all:",
                "--generate-hashes",
                "--python",
                str(python),
                str(req.relative_to(work)),
                "--no-header",
                "-o",
                str(lock),
            ],
            [
                "uv",
                "pip",
                "sync",
                "--require-hashes",
                "--only-binary",
                ":all:",
                "--python",
                str(venv / "bin/python"),
                str(lock),
            ],
            command,
        ]
        checks[name] = run_check(commands, work, child, root / f"{name}.log")
        if lock.exists():
            manifest["inputs"][name + "-lock"] = digest(lock.read_bytes())
    # The contract-validation job installs IVAC requirements before this check.
    contracts_env = dict(
        env, PATH=str(root / "ivac-env/bin") + os.pathsep + env["PATH"]
    )
    checks["contracts"] = run_check(
        [["bash", "scripts/validate-contracts.sh"]],
        work,
        contracts_env,
        root / "contracts.log",
    )
    log = root / "runner-provenance.log"
    if args.runner_inventory:
        validate(args.runner_inventory, "#RunnerInventory")
        (root / "runner-inventory.json").write_bytes(args.runner_inventory.read_bytes())
        inventory = json.loads((root / "runner-inventory.json").read_bytes())
        manifest["inputs"]["runner-inventory"] = digest(
            args.runner_inventory.read_bytes()
        )
        release = Path("/etc/os-release").read_text()
        observed = {
            "uvVersion": subprocess.check_output(
                ["uv", "--version"], text=True
            ).strip(),
            "popplerVersion": subprocess.check_output(
                ["pdftotext", "-v"], stderr=subprocess.STDOUT, text=True
            ).splitlines()[0],
        }
        ok = (
            os.getenv("GITHUB_ACTIONS") == "true"
            and os.getenv("ImageOS") == "ubuntu24"
            and inventory["imageVersion"] == os.getenv("ImageVersion")
            and "24.04" in release
            and all(inventory[k] == v for k, v in observed.items())
        )
        write(log, observed)
        status = "passed" if ok else "failed"
    else:
        log.write_text(
            "Reviewed runner image and action provenance unavailable for this local qualification.\n"
        )
        status = "blocked"
    checks["runner-provenance"] = {
        "status": status,
        "durationNs": 0,
        "peakRssKiB": 0,
        "evidence": digest(log.read_bytes()),
    }
    write(root / "manifest.json", manifest)
    receipt = {
        "manifest": digest((root / "manifest.json").read_bytes()),
        "checks": checks,
    }
    write(root / "receipt.json", receipt)
    validate(root / "receipt.json", "#Receipt")
    return all(c["status"] == "passed" for c in checks.values())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--runner-inventory", type=Path, help="reviewed CI inventory for this run"
    )
    parser.add_argument("cell", choices=export("matrix"))
    parser.add_argument("revision")
    for field in ("discovery", "archives", "output"):
        parser.add_argument(field, type=Path)
    sys.exit(0 if qualify(parser.parse_args()) else 1)
