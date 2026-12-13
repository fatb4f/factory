# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""Stage a public desktop settings preview. All content is exported by CUE."""

import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def render() -> dict[str, bytes]:
    # uv's offline flag does not control module resolution by child tools.
    offline = dict(os.environ, CUE_REGISTRY="none")
    subprocess.run(["cue", "vet", "-c", "./compute"], cwd=ROOT, env=offline, check=True)
    snapshot = subprocess.check_output(
        ["cue", "export", "./compute", "-e", "desktopSettings", "--out", "json"],
        cwd=ROOT, env=offline,
    )
    files = {"desktop-settings.json": snapshot}
    settings = json.loads(snapshot)
    # Render one immutable snapshot even if the checkout changes mid-run.
    for group in ("instructions", "configuration", "worktrees", "reviews"):
        for key, target in settings[group].items():
            if "preview" not in target:
                continue
            preview = target["preview"]
            name = preview["file"]
            if name in files or not re.fullmatch(r"[a-z][a-z0-9-]*\.(md|toml)", name):
                raise ValueError(f"unsafe or duplicate preview filename: {name!r}")
            expression = f"{group}[{json.dumps(key)}].preview.value"
            files[name] = subprocess.check_output(
                ["cue", "export", "json:", "-", "-e", expression, "--out", preview["format"]],
                cwd=ROOT, env=offline, input=snapshot,
            )
    return files


def stage() -> Path:
    files = render()
    directory = Path(tempfile.mkdtemp(prefix="factory-desktop-"))
    try:
        for name, content in files.items():
            with (directory / name).open("xb") as output:
                output.write(content)
    except BaseException:
        shutil.rmtree(directory)
        raise
    return directory


if __name__ == "__main__":
    if len(sys.argv) != 1:
        sys.exit("This preview takes no arguments and always uses a fresh directory.")
    print(stage())
