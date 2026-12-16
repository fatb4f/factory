"""Preserve a day's explicit admin exports locally. Never infer missing conversations."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import shutil
import subprocess
import tempfile
from datetime import date, datetime, time, timedelta
from pathlib import Path

from scripts.contract_io import encode, unique

from .generated import ARCHIVE_HOURS, ARCHIVE_PATH
from .policy import vet
from .worktrees import _git

ARCHIVE = Path(ARCHIVE_PATH)


class ExportError(ValueError):
    """Safe to display without disclosing source data or filesystem paths."""


def digest(path: Path) -> str:
    if path.is_symlink() or not path.is_file():
        raise ExportError("expected a regular, unlinked file")
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def discover(day: Path) -> tuple[list[dict], dict[str, Path], int]:
    records: list[dict] = []
    copies: dict[str, Path] = {}
    skipped = 0
    for folder in sorted(day.iterdir()):
        meta = folder / "summary.json"
        if folder.is_symlink() or meta.is_symlink():
            raise ExportError("linked conversation input")
        if not folder.is_dir() or not meta.is_file():
            skipped += 1
            continue
        payload = meta.read_bytes()
        info = json.loads(payload, object_pairs_hook=unique)
        if not isinstance(info, dict) or info.get("project") != "admin":
            skipped += 1
            continue
        key = folder.name
        if key == "generated" or not re.fullmatch("[a-z0-9][a-z0-9_-]*", key):
            raise ExportError("invalid conversation slug")
        if info.keys() - {"project", "summary", "issueKey", "milestone", "issue"}:
            raise ExportError("unexpected summary fields")
        if not isinstance(info.get("summary"), str) or not info["summary"].strip():
            raise ExportError("missing semantic summary")
        info["summary"] = info["summary"].strip()
        generated = folder / "generated"
        raw = [p for p in folder.iterdir() if p not in (meta, generated)]
        if len(raw) != 1 or not re.fullmatch(r"raw\.(txt|md|jsonl?)", raw[0].name):
            raise ExportError("expected one raw transcript and optional generated folder")
        files = {f"{key}/{raw[0].name}": raw[0], f"{key}/summary.json": meta}
        if generated.is_symlink():
            raise ExportError("linked deliverable folder")
        if generated.exists():
            for item in sorted(generated.iterdir()):
                if item.name.startswith(".") or not item.name.isprintable() or "\\" in item.name:
                    raise ExportError("invalid deliverable filename")
                files[f"generated/{key}/{item.name}"] = item
        hashes = {name: digest(src) for name, src in files.items()}
        if hashes[f"{key}/summary.json"] != hashlib.sha256(payload).hexdigest():
            raise ExportError("summary changed during inspection")
        entries = [{"path": name, "sha256": value} for name, value in hashes.items()]
        records.append(dict(info, id=key, files=entries))
        copies.update(files)
    return records, copies, skipped


def verify(folder: Path, index: bytes, hashes: dict[str, str]) -> None:
    actual = {}
    for path in folder.rglob("*"):
        if path.is_symlink():
            raise ExportError("linked archive entry")
        if not path.is_dir():
            actual[path.relative_to(folder).as_posix()] = digest(path)
    if actual != {**hashes, "index.json": hashlib.sha256(index).hexdigest()}:
        raise ExportError("archive conflict or incomplete copy")


def capture(root: Path, source: Path, day: date, apply: bool = False) -> dict:
    """A repeat verifies the entire day. Changed or incomplete snapshots never overwrite."""
    inbox = source.expanduser().absolute() / day.isoformat()
    target = root.resolve() / ARCHIVE / day.isoformat()
    if inbox.resolve() != inbox or target.resolve() != target:
        raise ExportError("linked conversation directory")
    if not inbox.is_dir():
        raise ExportError("daily export unavailable")
    records, copies, skipped = discover(inbox)
    result = {"records": len(records), "unclassified": skipped, "files": len(copies),
              "verified": False, "archiveCandidates": 0, "created": False}
    if not records:
        if target.exists():
            raise ExportError("archive exists but no matching source records remain")
        return result
    data = {"date": day.isoformat(), "records": records}
    vet("#Daily", data)
    index = encode(data) + b"\n"
    hashes = {f["path"]: f["sha256"] for r in records for f in r["files"]}

    # The whole private directory must be excluded. Also detect force-added files.
    outputs = [ARCHIVE / day.isoformat() / name for name in (*hashes, "index.json")]
    paths = f"{ARCHIVE}/\0" + "".join(f"{path}\0" for path in outputs)
    if (
        Path(_git(root, "rev-parse", "--show-toplevel")).resolve() != root.resolve()
        or _git(root, "ls-files", "--", str(ARCHIVE))
        or _git(root, "check-ignore", "--stdin", "-z", stdin=paths.encode(), optional=True) != paths
    ):
        raise ExportError("archive must be ignored and untracked")
    if target.exists():
        verify(target, index, hashes)
    elif apply:
        target.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=target.parent) as temp:
            stage = Path(temp) / "day"
            stage.mkdir(mode=0o700)
            for name, src in copies.items():
                dest = stage / name
                dest.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(src, dest, follow_symlinks=False)
            (stage / "index.json").write_bytes(index)
            verify(stage, index, hashes)
            stage.rename(target)
        result["created"] = True
    else:
        return result
    result["verified"] = True
    end = datetime.combine(day, time.max).astimezone()
    if not skipped and datetime.now().astimezone() - end > timedelta(hours=ARCHIVE_HOURS):
        result["archiveCandidates"] = len(records)
    return result


def handle(args: argparse.Namespace) -> dict:
    try:
        return capture(args.root, args.source, args.date, args.apply)
    except ExportError:
        raise
    except (OSError, RuntimeError, OverflowError, subprocess.SubprocessError, ValueError):
        # Neither input details nor CUE diagnostics belong in the CLI report.
        raise ExportError("daily capture failed: check exports, policy and archive integrity") from None


def register(subparsers: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    parser = subparsers.add_parser("conversations", allow_abbrev=False, help="inspect a local day of admin exports")
    parser.add_argument("--source", type=Path, default=Path.home() / "ChatGPT")
    parser.add_argument("--date", type=date.fromisoformat, default=date.today() - timedelta(days=1))
    parser.add_argument("--apply", action="store_true", help="write a verified, ignored snapshot")
    parser.set_defaults(handler=handle)
