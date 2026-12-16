"""Manage only marked admin checkouts, using the cached origin/main tip."""

import argparse
import os
import re
import subprocess
from pathlib import Path
from typing import Any

from .generated import ARCHIVE_PATH, SPARSE_PATHS

MAIN = "refs/remotes/origin/main"
TOPIC = re.compile(r"(feat|fix|docs|chore|contracts|test)/[1-9][0-9]*-[a-z0-9]+(-[a-z0-9]+)*")
MARK = "factory-admin-owner"


def _git(root: Path, *args: str, optional: bool = False, stdin: bytes | None = None) -> str:
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env.update(GIT_GRAFT_FILE=os.devnull, GIT_NO_LAZY_FETCH="1", GIT_NO_REPLACE_OBJECTS="1")
    run = subprocess.run(
        ["git", "--no-optional-locks", "-C", str(root), "-c", "advice.graftFileDeprecated=false",
         "-c", "core.fsmonitor=false", *args],
        input=stdin, capture_output=True, env=env, check=False,
    )
    if optional and run.returncode == 1:
        return ""
    if run.returncode == 1 and args[0] == "merge-base":
        raise RuntimeError("integration into cached origin/main is unverified")
    if run.returncode:
        raise RuntimeError(f"git {args[0]} failed: {os.fsdecode(run.stderr).strip()}")
    return os.fsdecode(run.stdout).removesuffix("\n")


def _ref(root: Path, ref: str) -> str:
    return _git(root, "rev-parse", "--verify", "--quiet", ref, optional=True)


def _common(root: Path) -> Path:
    return Path(_git(root, "rev-parse", "--path-format=absolute", "--git-common-dir"))


def _trees(root: Path) -> dict[Path, dict[str, str]]:
    trees = {}
    for record in _git(root, "worktree", "list", "--porcelain", "-z").split("\0\0"):
        if record:
            row = {}
            for field in record.split("\0"):
                key, _, value = field.partition(" ")
                row[key] = value
            trees[Path(row["worktree"])] = row
    return trees


def _marker(path: Path, common: Path) -> Path:
    private = Path(_git(path, "rev-parse", "--absolute-git-dir"))
    if private.resolve().parent != common / "worktrees" or path.is_symlink():
        raise ValueError("not a linked worktree of this repository")
    backlink = private / (private / "gitdir").read_text().removesuffix("\n")
    if backlink.resolve() != path / ".git":
        raise ValueError("worktree backlink mismatch")
    return private / MARK


def _dirty(path: Path, *, ignored: bool = True) -> bool:
    if _git(path, "status", "--porcelain", "--ignored" if ignored else "--ignored=no",
            "--untracked-files=all",
            "--ignore-submodules=none"):
        return True
    # Assume-unchanged and materialized skip-worktree paths can mask edits.
    return any(
        item[0].islower() or (item.startswith("S ") and os.path.lexists(path / item[2:]))
        for item in _git(path, "ls-files", "-v", "-z").split("\0") if item
    )


def inventory(root: Path) -> dict[str, Any]:
    tip = _ref(root, MAIN)
    common = _common(root)
    rows = []
    for path, info in _trees(root).items():
        stale = "prunable" in info or not path.is_dir()
        owner = None
        if not stale and (path / ".git").is_file():
            try:
                mark = _marker(path, common)
                if mark.is_file() and not mark.is_symlink():
                    owner = mark.read_text().strip()
            except (OSError, ValueError, RuntimeError):
                pass
        rows.append({
            "path": str(path), "head": info.get("HEAD"), "branch": info.get("branch"),
            "locked": "locked" in info, "owner": owner, "dirty": _dirty(path) if owner else None,
            "stale": stale or (owner == "main" and info.get("HEAD") != tip),
        })
    return {"origin_main": tip or None, "worktrees": rows}


def _owned(path: Path, common: Path, trees: dict[Path, dict[str, str]],
           owner: str, branch: str = "") -> str:
    row = trees.get(path, {})
    if not row or "locked" in row or "prunable" in row or not path.is_dir():
        raise ValueError("missing, stale or locked worktree")
    marker = _marker(path, common)
    if marker.is_symlink() or not marker.is_file() or marker.read_text() != owner:
        raise ValueError("worktree ownership mismatch")
    pending = ("MERGE_HEAD", "CHERRY_PICK_HEAD", "REVERT_HEAD", "rebase-merge",
               "rebase-apply", "sequencer", "BISECT_START", "index.lock")
    if any((marker.parent / file).exists() for file in pending):
        raise ValueError("operation in progress")
    if row.get("branch", "") != branch or (not branch and "detached" not in row):
        raise ValueError("unexpected worktree branch")
    return row["HEAD"]


def manage(args: argparse.Namespace) -> dict[str, Any]:
    root, action, topic = args.root, args.action, args.topic
    if action == "list":
        return inventory(root)
    if (action == "prune") != bool(args.kind) or (action == "test") != bool(args.pin):
        raise ValueError("use --kind only for prune and --pin only for test, both required")
    kind = args.kind or ("main" if action == "reconcile" else action)
    if (kind == "main" and topic) or (kind != "main" and not TOPIC.fullmatch(topic)):
        raise ValueError("use a topic such as feat/123-example only for disposable worktrees")

    common, trees = _common(root), _trees(root)
    default = (common.parent if common.name == ".git" else common).parent / "factory-worktrees"
    home = Path(os.environ.get("FACTORY_WORKTREE_ROOT") or default).resolve()
    if home.is_relative_to(common) or any(
        parent in trees or os.path.lexists(parent / ".git") for parent in (home, *home.parents)
    ):
        raise ValueError("worktree root must be outside existing checkouts")
    main = home / "admin-main"
    name = topic.replace("/", "-")
    path = main if kind == "main" else home / (("test-" if kind == "test" else "") + name)
    tip, branch = _ref(root, MAIN), f"refs/heads/{topic}"
    if not tip or _git(root, "cat-file", "-t", tip) != "commit":
        raise ValueError("no cached origin/main commit")
    owner = f"{kind} {topic}".strip()
    result = {"action": action, "path": str(path), "origin_main": tip, "apply": args.apply}
    if action in ("prune", "reconcile"):
        head = _owned(path, common, trees, owner, branch if kind == "integration" else "")
        if _dirty(path, ignored=action == "prune"):
            raise ValueError("unpreserved changes or ignored files")
        _git(root, "merge-base", "--is-ancestor", head, tip)
        if action == "prune":
            if _owned(main, common, trees, "main") != tip or _dirty(main, ignored=False):
                raise ValueError("reconcile admin main before pruning")
            _git(root, "merge-base", "--is-ancestor", branch, tip)
            if Path.cwd().is_relative_to(path) or root.resolve().is_relative_to(path):
                raise ValueError("cannot remove the current worktree")
            # Either checkout can have held detached work preserved only by HEAD's reflog.
            for commit in set(_git(path, "reflog", "show", "--format=%H", "HEAD").split()):
                _git(root, "merge-base", "--is-ancestor", commit, tip)
            if args.apply:
                _git(root, "worktree", "remove", str(path))
        elif head != tip:
            # A new ignore rule can expose private files without overwriting them.
            archive = Path(ARCHIVE_PATH)
            if os.path.lexists(path / archive):
                protected = [str(p / ".gitignore") for p in archive.parents]
                if _git(path, "diff", "--name-only", head, tip, "--", ARCHIVE_PATH, *protected):
                    raise ValueError("incoming revision changes private archive protection")
            # In a sparse checkout, --no-overwrite-ignore alone can miss collisions.
            added = _git(path, "diff", "--name-only", "-z", "--no-renames",
                         "--diff-filter=A", head, tip, "--")
            for name in filter(None, added.split("\0")):
                if os.path.lexists(path / name) or any(
                    parent.is_symlink() or (parent.exists() and not parent.is_dir())
                    for parent in (path / rel for rel in Path(name).parents)
                ):
                    raise ValueError("incoming path would overwrite local data")
            if args.apply:
                _git(path, "switch", "--detach", "--no-overwrite-ignore", tip)
        return {**result, "head": head}

    if path in trees or os.path.lexists(path):
        raise ValueError("worktree path already exists or is registered")
    mode, pin = ["--detach"], tip
    if kind == "integration":
        if _ref(root, branch) or _ref(root, f"refs/remotes/origin/{topic}"):
            raise ValueError("topic already exists locally or in cached remote refs")
        mode = ["--no-track", "-b", topic]
    if kind == "test":
        pin = args.pin
        if len(pin) != len(tip) or not re.fullmatch("[a-f0-9]+", pin) or _ref(root, branch) != pin:
            raise ValueError("test pin must equal the full local topic commit")
    # Fail before creation on Git without per-worktree sparse setup, or a
    # legacy shared sparse configuration that would need migration.
    version = re.match(r"git version (\d+)\.(\d+)", _git(root, "version"))
    if not version or tuple(map(int, version.groups())) < (2, 37):
        raise ValueError("admin sparse checkouts require Git 2.37+")
    if _git(root, "config", "--local", "--bool", "core.sparseCheckout", optional=True) == "true":
        raise ValueError("shared sparse configuration needs separate migration")
    for directory in SPARSE_PATHS:
        if _git(root, "cat-file", "-t", f"{pin}:{directory}") != "tree":
            raise ValueError("invalid sparse directory")
    if args.apply:
        _git(root, "worktree", "add", "--no-checkout", *mode, str(path), pin)
        _git(path, "sparse-checkout", "set", "--cone", "--", *SPARSE_PATHS)
        _git(path, "read-tree", "-mu", "HEAD")
        if _ref(path, "HEAD") != pin or _git(path, "config", "--bool", "extensions.worktreeConfig") != "true":
            raise ValueError("checkout pin or worktree isolation mismatch")
        with _marker(path, common).open("x") as mark:
            mark.write(owner)
    return {**result, "head": pin}


def register(subparsers: argparse._SubParsersAction) -> None:
    parser = subparsers.add_parser("worktrees", allow_abbrev=False, help="manage local admin checkouts")
    parser.add_argument("action", nargs="?", default="list",
                        choices=("list", "main", "integration", "test", "reconcile", "prune"))
    parser.add_argument("--topic", default="", help="task branch, e.g. feat/123-example")
    parser.add_argument("--pin", help="full topic commit for a detached test checkout")
    parser.add_argument("--kind", choices=("integration", "test"), help="prune target")
    parser.add_argument("--apply", action="store_true")
    parser.set_defaults(handler=manage)
