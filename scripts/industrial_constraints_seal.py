"""Seal an explicitly admitted event-watch candidate in a new native runs directory."""

import argparse
import fcntl
import json
import os
from pathlib import Path
import re
import stat
import subprocess
from tempfile import TemporaryDirectory

from artifact_integrity import digest, verified_artifacts
from industrial_constraints_authority import verify_contract_revision

ROOT = Path(__file__).resolve().parents[1]
AUTHORITY = "./contracts/world/industrial-constraints:industrialconstraints"
RUNS = ROOT / "world/industrial-constraints/runs"


def unique_object(pairs):
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise ValueError("duplicate JSON key")
    return obj


def persist(path, data):
    with path.open("xb") as stream:
        stream.write(data)
        stream.flush()
        os.fsync(stream.fileno())


def seal(candidate, runs=RUNS):
    """Hash persisted files before committing the whole directory under its run ID."""
    fd = os.open(candidate, os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        manifest = json.loads(read_regular(fd, "manifest.json"), object_pairs_hook=unique_object)
        _seal(fd, manifest, runs)
    finally:
        os.close(fd)


def read_regular(directory_fd, name):
    fd = os.open(name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=directory_fd)
    with os.fdopen(fd, "rb") as stream:
        if not stat.S_ISREG(os.fstat(stream.fileno()).st_mode):
            raise ValueError(f"expected a regular file: {name}")
        return stream.read()


def _seal(candidate_fd, manifest, runs):
    run_id = manifest["runID"]
    if not re.fullmatch(r"[0-9]{8}T[0-9]{6}Z", run_id):
        raise ValueError("invalid native run ID")
    names = json.loads(subprocess.check_output(
        ["cue", "export", AUTHORITY, "-e", "#EventWatchRunManifest.artifacts"], cwd=ROOT
    ))
    if manifest.get("artifacts") != names:
        raise ValueError("invalid event-watch artifact mapping")
    with TemporaryDirectory(dir=runs, prefix=".seal-") as staging:
        stage = Path(staging) / run_id
        stage.mkdir()
        for name in names.values():
            persist(stage / name, read_regular(candidate_fd, name))
        def read(name):
            return (stage / name).read_bytes()
        if "digests" not in manifest:
            manifest["digests"] = {role: digest(read(name)) for role, name in names.items()}
        artifacts = verified_artifacts(manifest, read)
        evidence = json.loads(artifacts["evidence"], object_pairs_hook=unique_object)
        payload = {"manifest": manifest, "evidence": evidence}
        qualified = subprocess.check_output(
            ["cue", "export", AUTHORITY, "json:", "-", "-d", "#EventWatchSeal"],
            cwd=ROOT, input=json.dumps(payload, allow_nan=False).encode(),
        )
        if json.loads(qualified) != payload:
            raise ValueError("incomplete native evidence or decision")
        verify_contract_revision(ROOT, manifest, "HEAD", evidence)
        persist(stage / "manifest.json", (json.dumps(manifest, indent=2) + "\n").encode())
        stage_fd = os.open(stage, os.O_DIRECTORY)
        try:
            os.fsync(stage_fd)
        finally:
            os.close(stage_fd)
        runs_fd = os.open(runs, os.O_DIRECTORY)
        try:
            fcntl.flock(runs_fd, fcntl.LOCK_EX)
            destination = runs / run_id
            if os.path.lexists(destination):
                raise FileExistsError(destination)
            stage.rename(destination)
            os.fsync(runs_fd)
        finally:
            os.close(runs_fd)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("candidate", type=Path, help="prepared directory containing authored manifest and artifacts")
    args = parser.parse_args()
    seal(args.candidate)
