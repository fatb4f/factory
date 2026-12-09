"""Realize the checked-out CUE plan. Bootstrap imports only the standard library."""

import argparse
import fcntl
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SUITES = ("regulatory", "contracts", "integration")


class Blocked(Exception):
    pass


def digest(data):
    return hashlib.sha256(data).hexdigest()


def clean_env(offline):
    env = {
        k: v
        for k, v in os.environ.items()
        if not k.startswith(
            (
                "GIT_",
                "BASH_FUNC_",
                "PYTEST_",
                "PYTHON",
                "PIP_",
                "UV_",
                "CONDA_",
                "VIRTUAL_ENV",
            )
        )
        and k not in ("BASH_ENV", "ENV", "__PYVENV_LAUNCHER__")
    }
    # A previously activated venv must not supply CUE, uv or Poppler.
    env["PATH"] = os.pathsep.join(
        d
        for d in os.get_exec_path()
        if Path(d).is_absolute() and not (Path(d).parent / "pyvenv.cfg").exists()
    )
    env.update(
        CUE_REGISTRY="none",
        PYTHONNOUSERSITE="1",
        PYTHONDONTWRITEBYTECODE="1",
        UV_NO_CONFIG="1",
        GIT_NO_REPLACE_OBJECTS="1",
    )
    if "UV_CACHE_DIR" in os.environ:
        env["UV_CACHE_DIR"] = os.environ["UV_CACHE_DIR"]
    if offline:
        env.update(UV_OFFLINE="1", UV_PYTHON_DOWNLOADS="never")
    return env


def run(env, reason, *cmd, data=None):
    try:
        result = subprocess.run(
            cmd,
            check=False,
            env=env,
            cwd=ROOT,
            input=data,
            text=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
        )
    except OSError as e:
        raise Blocked(reason) from e
    if result.returncode:
        print(result.stdout, file=sys.stderr)
        raise Blocked(reason)
    return result.stdout.strip()


def checked_input(env, name):
    path = ROOT / name
    if not path.is_file() or path.resolve() != path or ROOT not in path.parents:
        raise Blocked(f"missing or unsafe input: {name}")
    content = path.read_bytes()
    blob = run(
        env, f"untracked input: {name}", "git", "rev-parse", "--verify", ":" + name
    )
    if blob != run(env, "cannot hash input", "git", "hash-object", name):
        raise Blocked(f"unstaged dependency input: {name}")
    return content


def pins(data, hashed):
    # Accept only the exact requirements dialect generated for this adapter.
    result = {}
    for line in data.decode().replace("\\\n", " ").splitlines():
        if not line or line.startswith("#"):
            continue
        flags = r"(?:\s+--hash=sha256:[a-f0-9]{64})+" if hashed else ""
        match = re.fullmatch(
            r"([A-Za-z0-9_.-]+)(?:\[[A-Za-z0-9_,.-]+\])?==([A-Za-z0-9.+_-]+)" + flags,
            line,
        )
        if not match:
            raise Blocked("expected exact pins and a fully hashed closure")
        name = re.sub("[-_.]+", "-", match[1]).lower()
        if name in result:
            raise Blocked("duplicate dependency")
        result[name] = match[2]
    if not result:
        raise Blocked("empty requirements")
    return result


def load_plan(env, receipt):
    raw = run(
        env,
        "CUE unavailable or invalid profile",
        "cue",
        "export",
        "./ivac",
        "-e",
        "environmentPlan",
    )
    plan = json.loads(raw)
    q = plan["qualification"]
    for tool, args in {
        "cue": ["version"],
        "uv": ["--version"],
        "pdftotext": ["-v"],
    }.items():
        output = run(env, f"missing executable: {tool}", tool, *args)
        version = (
            output.splitlines()[0].split()[1 if tool == "uv" else 2].removeprefix("v")
        )
        receipt["tools"][tool] = version
        if version != q["tools"][tool]:
            raise Blocked(
                f"incompatible {tool}: expected {q['tools'][tool]}, observed {version}"
            )
    for name in q["requiredFiles"]:
        path = ROOT / name
        if not path.is_file() or path.resolve() != path:
            raise Blocked(f"missing or unsafe provisioning input: {name}")
    manifest = checked_input(env, plan["requirements"])
    closure = checked_input(env, q["closure"])
    receipt["inputs"] = {
        "plan": digest(raw.encode()),
        "manifest": digest(manifest),
        "closure": digest(closure),
        "adapter": digest(Path(__file__).read_bytes()),
        "worktree": digest(os.fsencode(ROOT)),
    }
    if not closure.startswith(f"# manifest-sha256: {digest(manifest)}\n".encode()):
        raise Blocked("stale closure: recompile declared requirements")
    expected = pins(closure, True)
    if not pins(manifest, False).items() <= expected.items():
        raise Blocked("direct pins differ from closure")
    return plan, expected


IDENTITY = """
import json, sys, sysconfig
print(json.dumps([sys.prefix, sys.base_prefix, sys.version.split()[0], sys.executable,
                  sysconfig.get_path('purelib'), sysconfig.get_path('platlib')]))
"""

OBSERVE = """
import importlib, importlib.metadata as md, json, pathlib, re, sys
q = json.loads(sys.argv[1])
for name in q["imports"]:
    module = importlib.import_module(name)
    if not pathlib.Path(module.__file__).resolve().is_relative_to(sys.prefix):
        sys.exit(f"external import: {name}")
import pydantic
if int(pydantic.__version__.split('.')[0]) != q["pydanticMajor"] or not hasattr(pydantic.BaseModel, 'model_validate'):
    sys.exit("incompatible Pydantic")
print(json.dumps({re.sub("[-_.]+", "-", d.name).lower(): d.version for d in md.distributions()}))
"""


def realize(env, plan, expected, receipt):
    venv = ROOT / plan["location"]
    python = venv / "bin/python"
    q = plan["qualification"]
    provision = receipt["action"] == "provision"
    if (
        venv.is_symlink()
        or (venv / "bin").is_symlink()
        or (venv / "pyvenv.cfg").is_symlink()
    ):
        raise Blocked("unsafe virtual environment path")
    if not venv.exists() and provision:
        run(env, "uv venv failed", "uv", "venv", "--python", q["python"], str(venv))
    if not (venv / "pyvenv.cfg").is_file():
        raise Blocked("missing isolated environment")
    for exe in (python, venv / "bin/python3"):
        prefix, base, version, invoked, *libs = json.loads(
            run(env, "cannot inspect interpreter", str(exe), "-I", "-B", "-c", IDENTITY)
        )
        receipt.update(python=version, interpreter=str(exe.relative_to(ROOT)))
        if (
            Path(prefix) != venv
            or prefix == base
            or Path(invoked) != exe
            or not version.startswith(q["python"] + ".")
            or any(
                Path(p).resolve() != Path(p) or venv not in Path(p).parents
                for p in libs
            )
            or re.search(
                r"(?im)^include-system-site-packages\s*=\s*true",
                (venv / "pyvenv.cfg").read_text(),
            )
        ):
            raise Blocked("wrong or unisolated Python interpreter")
    for tool in (*q["tools"], "bash", "git", "jq", "sha256sum"):
        if (venv / "bin" / tool).exists():
            raise Blocked(f"environment shadows external tool: {tool}")
    env.update(VIRTUAL_ENV=str(venv), PATH=str(venv / "bin") + os.pathsep + env["PATH"])
    if provision:
        # A lock may not introduce unrelated distributions. Resolve against its
        # constraints without refreshing any pins, then install only hashed wheels.
        resolved = run(
            env,
            "uv synchronization failed: closure resolution",
            "uv",
            "pip",
            "compile",
            "--python",
            str(python),
            "--no-build",
            "--no-header",
            "--no-annotate",
            "--quiet",
            "-c",
            q["closure"],
            plan["requirements"],
        )
        if pins(resolved.encode(), False) != expected:
            raise Blocked("closure differs from resolved requirements")
        run(
            env,
            "uv synchronization failed",
            "uv",
            "pip",
            "sync",
            "--python",
            str(python),
            "--no-build",
            "--require-hashes",
            "--strict",
            q["closure"],
        )
    receipt["provisioning"] = "ready"
    actual = json.loads(
        run(
            env,
            "required import or Pydantic API unavailable",
            str(python),
            "-I",
            "-B",
            "-c",
            OBSERVE,
            json.dumps(q),
        )
    )
    receipt["packages"] = actual
    if actual != expected:
        raise Blocked("installed distributions differ from closure")
    run(env, "inconsistent dependencies", "uv", "pip", "check", "--python", str(python))


def vet(env, receipt):
    run(
        env,
        "invalid receipt",
        "cue",
        "vet",
        "-c",
        "./ivac",
        "json:",
        "-",
        "-d",
        "#EnvironmentReceipt",
        data=json.dumps(receipt),
    )


def execute(args, env, receipt, state):
    receipt["revision"] = run(env, "unknown revision", "git", "rev-parse", "HEAD")
    plan, expected = load_plan(env, receipt)
    if args.action == "validate":
        try:
            previous = json.loads(state.read_text())
            vet(env, previous)
            if previous["qualification"] != "passed" or any(
                previous[k] != receipt[k] for k in ("revision", "inputs", "tools")
            ):
                raise ValueError
        except (OSError, ValueError, KeyError, TypeError, Blocked) as e:
            raise Blocked(
                "missing or stale qualification: provision or qualify again"
            ) from e
        if args.suite in ("contracts", "all"):
            if not (ROOT / "operations/project_layout.py").is_file():
                raise Blocked("contracts require a full checkout")
            for tool in ("jq", "sha256sum"):
                run(env, f"missing executable: {tool}", tool, "--version")
    realize(env, plan, expected, receipt)
    if args.action == "validate" and any(
        receipt[k] != previous.get(k) for k in ("python", "interpreter", "packages")
    ):
        raise Blocked("changed environment: requalify")
    receipt.update(qualification="passed", execution="not-requested")
    if args.action == "validate":
        for suite in SUITES if args.suite == "all" else (args.suite,):
            result = subprocess.run(
                ["bash", plan["qualification"]["suites"][suite]],
                check=False,
                cwd=ROOT,
                env=env,
            )
            receipt["suites"][suite] = result.returncode
        failed = [s for s, code in receipt["suites"].items() if code]
        receipt["execution"] = "failed" if failed else "passed"
        if failed:
            receipt["failure"] = "failed suites: " + ", ".join(failed)
    vet(env, receipt)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("provision", "qualify", "validate"))
    parser.add_argument("--project", choices=("ivac",), required=True)
    parser.add_argument("--offline", action="store_true")
    parser.add_argument("--suite", choices=(*SUITES, "all"), default="all")
    args = parser.parse_args()
    env = clean_env(args.offline)
    receipt = {
        "apiVersion": "factory.worktree-receipt/v1",
        "project": args.project,
        "action": args.action,
        "offline": args.offline,
        "tools": {},
        "suites": {},
        "provisioning": "pending",
        "qualification": "blocked",
        "execution": "blocked",
    }
    gitdir = Path(
        run(env, "missing worktree", "git", "rev-parse", "--absolute-git-dir")
    )
    state = gitdir / "ivac-environment.json"
    with (gitdir / "ivac-environment.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        try:
            execute(args, env, receipt, state)
        except (Blocked, OSError, ValueError, KeyError, IndexError) as exc:
            receipt["failure"] = (
                str(exc) if isinstance(exc, Blocked) else type(exc).__name__
            )
            if receipt["provisioning"] == "pending" and args.action == "provision":
                receipt["provisioning"] = "failed"
            receipt.update(qualification="failed", execution="blocked")
            if "cue" in receipt["tools"]:
                try:
                    vet(env, receipt)
                except Blocked:
                    receipt["failure"] += " (receipt validation unavailable)"
        data = json.dumps(receipt, sort_keys=True)
        with tempfile.NamedTemporaryFile("w", dir=gitdir, delete=False) as tmp:
            tmp.write(data + "\n")
        os.replace(tmp.name, state)
        print(data)
        return int("failure" in receipt)


if __name__ == "__main__":
    sys.exit(main())
