"""Cache the exact release archives from a frozen discovery record."""

import argparse
import hashlib
import json
import shutil
import tempfile
import urllib.request
from pathlib import Path

from common import validate


def prepare(path, cache):
    validate(path, "#Discovery")
    data = json.loads(path.read_bytes())
    cache.mkdir(mode=0o700, parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=cache) as scratch:
        tmp = Path(scratch)
        for pair in data["artifacts"].values():
            for artifact in pair.values():
                url = artifact["source"]
                target = cache / url.split("/")[-1]
                download = tmp / "archive"
                if not target.is_file():
                    with (
                        urllib.request.urlopen(url, timeout=120) as response,
                        download.open("wb") as out,
                    ):
                        shutil.copyfileobj(response, out)
                source = target if target.is_file() else download
                with source.open("rb") as stream:
                    actual = hashlib.file_digest(stream, "sha256").hexdigest()
                if artifact["digest"] != "sha256:" + actual:
                    raise ValueError(f"archive checksum mismatch for {target.name}")
                if source == download:
                    download.replace(target)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("discovery", type=Path)
    p.add_argument("archives", type=Path)
    args = p.parse_args()
    prepare(args.discovery, args.archives)
