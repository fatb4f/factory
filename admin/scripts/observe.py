"""Independent, offline uv measurements. No file in the observed tree is written."""

import hashlib
import os
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory
import time
import tomllib


def millis() -> int:
    return time.time_ns() // 1_000_000


def sha(data: bytes) -> str:
    return "sha256:" + hashlib.sha256(data).hexdigest()


def read_file(path: Path) -> bytes | None:
    if path.is_symlink():
        raise ValueError("symlink at observation boundary")
    if not path.exists():
        return None
    if not path.is_file():
        raise ValueError("non-file at observation boundary")
    return path.read_bytes()


def confined(tree: Path, root: str) -> Path:
    if not re.fullmatch(r"[a-zA-Z0-9_-]+(/[a-zA-Z0-9_-]+)*", root):
        raise ValueError("invalid relative project root")
    base = tree.resolve(strict=True)
    current = base
    for part in root.split("/"):
        if current.is_symlink() or (current.exists() and not current.is_dir()):
            raise ValueError("unsafe project ancestor")
        parent = read_file(current / "pyproject.toml")
        if parent is not None:
            tools = tomllib.loads(parent.decode()).get("tool", {})
            if not isinstance(tools, dict) or not isinstance(tools.get("uv", {}), dict):
                raise ValueError("invalid ancestor tool configuration")
            if "workspace" in tools.get("uv", {}):
                raise ValueError("ancestor workspace needs a separate policy")
        if read_file(current / "uv.toml") is not None:
            raise ValueError("unmodeled uv configuration")
        current /= part
    if current.resolve() != current or current.is_symlink():
        raise ValueError("unsafe project root")
    if read_file(current / "uv.toml") is not None:
        raise ValueError("unmodeled uv configuration")
    return current


def freshness(manifest: bytes, lock: bytes) -> str | None:
    # Limit the first observer to static virtual projects without dependencies.
    # Never permit local path resolution, build hooks or inherited uv configuration.
    try:
        doc = tomllib.loads(manifest.decode())
        resolver = tomllib.loads(lock.decode())
    except (UnicodeError, tomllib.TOMLDecodeError):
        return None
    if (set(doc) != {"project", "tool"} or doc["tool"] != {"uv": {"package": False}}
            or not isinstance(doc["project"], dict)
            or set(doc["project"]) != {"dependencies", "name", "requires-python", "version"}
            or doc["project"]["dependencies"] != []):
        return None
    packages = resolver.get("package")
    if (set(resolver) != {"version", "revision", "package", "requires-python"}
            or not isinstance(packages, list) or len(packages) != 1
            or not isinstance(packages[0], dict)
            or set(packages[0]) != {"name", "version", "source"}
            or packages[0]["source"] != {"virtual": "."}):
        return None
    with TemporaryDirectory() as directory:
        base = Path(directory)
        (base / "pyproject.toml").write_bytes(manifest)
        (base / "uv.lock").write_bytes(lock)
        env = {"PATH": os.environ["PATH"], "HOME": directory, "UV_CACHE_DIR": str(base / "cache"),
               "UV_NO_PROGRESS": "1", "LC_ALL": "C"}
        p = subprocess.run(["uv", "lock", "--check", "--offline", "--no-build",
                            "--no-config", "--no-python-downloads", "--python", sys.executable],
                           env=env, cwd=base, capture_output=True, timeout=30)
        if p.returncode == 0:
            return "fresh"
        if p.returncode == 1 and b"The lockfile at `uv.lock` needs to be updated" in p.stderr:
            return "stale"
        return None


def observe(tree: Path, project: dict) -> dict:
    path = confined(tree, project["root"])
    manifest = read_file(path / "pyproject.toml")
    lock = read_file(path / "uv.lock")
    measurement = None
    if manifest is not None and lock is not None:
        measurement = freshness(manifest, lock)
    return {"id": project["id"], "root": project["root"],
            "manifest": sha(manifest) if manifest is not None else None,
            "lock": sha(lock) if lock is not None else None,
            "freshness": measurement, "observedAt": millis()}
