"""Local POSIX store. The index rename commits both immutable artifacts."""

from contextlib import contextmanager
import fcntl
from hashlib import sha256
import os
from pathlib import Path
import re
import stat
import uuid

from .project import check_run, decode, encode, markdown, project


@contextmanager
def directory(path):
    fd = os.open(path, os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX)
        yield fd
    finally:
        os.close(fd)


def read(fd, name):
    handle = os.open(name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=fd)
    with os.fdopen(handle, "rb") as stream:
        if not stat.S_ISREG(os.fstat(handle).st_mode):
            raise ValueError(f"unexpected file type: {name}")
        return stream.read()


def index_for(runs):
    return {"runs": runs, "latest": max(runs, default=None)}


def verify_index(fd, pending):
    names = set(os.listdir(fd))
    runs = {}
    if "index.json" not in names:
        if any(not re.fullmatch(r"\.stage-[a-f0-9]{32}", name) for name in names):
            raise ValueError("missing publication index with retained artifacts")
        # Establish an empty commit point before linking the first immutable file.
        write(fd, "index.json", encode(index_for(runs)))
        os.fsync(fd)
    else:
        index = decode(read(fd, "index.json"))
        runs = index["runs"]
        if not isinstance(runs, dict) or index != index_for(runs):
            raise ValueError("invalid publication index")
        names.remove("index.json")
    for run_id, digests in runs.items():
        if not re.fullmatch("[0-9]{8}T[0-9]{6}Z", run_id) or set(digests) != {"json", "md"}:
            raise ValueError("invalid index entry")
        for extension, digest in digests.items():
            name = f"{run_id}.{extension}"
            if sha256(read(fd, name)).hexdigest() != digest:
                raise ValueError(f"indexed artifact differs: {name}")
            names.remove(name)
    # A killed writer can leave staged files and unindexed immutable links.
    # Only the exact candidate can finish those links. Never adopt a different run.
    for name in names:
        if re.fullmatch(r"\.stage-[a-f0-9]{32}", name):
            continue
        if name not in pending or read(fd, name) != pending[name]:
            raise ValueError(f"unexpected or conflicting unindexed artifact: {name}")
    return runs


def write(fd, name, data, *, replace=False):
    stage = ".stage-" + uuid.uuid4().hex
    stream = os.open(stage, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o644, dir_fd=fd)
    try:
        with os.fdopen(stream, "wb") as handle:
            handle.write(data)
            handle.flush()
            os.fsync(handle.fileno())
        if replace:
            os.replace(stage, name, src_dir_fd=fd, dst_dir_fd=fd)
        else:
            os.link(stage, name, src_dir_fd=fd, dst_dir_fd=fd)
    finally:
        try:
            os.unlink(stage, dir_fd=fd)
        except FileNotFoundError:
            pass


def publish(root: Path, target_id, run_id):
    run = project(target_id, run_id)
    check_run(run)
    if run["publication"] != "admitted":
        raise ValueError("only admitted projections can enter history")
    target = root / run["targetID"]
    with directory(root) as parent:
        target.mkdir(exist_ok=True)
        os.fsync(parent)
    products = {f"{run_id}.json": encode(run), f"{run_id}.md": markdown(run)}
    with directory(target) as fd:
        runs = verify_index(fd, products)
        if run_id in runs:
            raise ValueError(f"duplicate run: {run_id}")
        digests = {}
        for name, data in products.items():
            if name not in os.listdir(fd):
                write(fd, name, data)
            persisted = read(fd, name)
            if persisted != data:
                raise ValueError(f"installed artifact differs from the admitted projection: {name}")
            digests[name.rsplit(".", 1)[1]] = sha256(persisted).hexdigest()
        os.fsync(fd)
        runs[run_id] = digests
        write(fd, "index.json", encode(index_for(runs)), replace=True)
        os.fsync(fd)
