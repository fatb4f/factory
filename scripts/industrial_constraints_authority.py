"""Resolve the native event-watch authority from its declared original Git tree."""

import json
import os
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory


def verify_contract_revision(repo, manifest, tree, evidence, *, retained=False):
    directory = "contracts/world/industrial-constraints"
    revision = manifest["contractRevision"]
    if manifest["contractPath"] != f"{directory}/contract.cue" or not re.fullmatch("[0-9a-f]{40}", revision):
        raise ValueError("invalid native contract reference")
    env = {key: value for key, value in os.environ.items() if not key.startswith("GIT_")}
    env.update(GIT_NO_REPLACE_OBJECTS="1", GIT_GRAFT_FILE=os.devnull, GIT_NO_LAZY_FETCH="1")

    def git(*args):
        return subprocess.check_output(["git", "-c", "advice.graftFileDeprecated=false", *args], cwd=repo, env=env)

    if retained and git("cat-file", "-t", revision).strip() == b"blob":
        # The September 21 seal identifies contract.cue by blob, not by commit.
        if git("rev-parse", f"{tree}:{manifest['contractPath']}").decode().strip() != revision:
            raise ValueError("declared contract blob differs from the sealed tree")
        revision = tree
    git("merge-base", "--is-ancestor", revision, tree)
    with TemporaryDirectory() as temp:
        root = Path(temp)
        files = []
        for entry in git("ls-tree", "-z", f"{revision}:{directory}").split(b"\0"):
            if not entry:
                continue
            metadata, raw_name = entry.split(b"\t", 1)
            name = os.fsdecode(raw_name)
            if not name.endswith(".cue"):
                continue
            mode, kind, oid = metadata.decode().split()
            if kind != "blob" or mode != "100644":
                raise ValueError("unexpected native contract object")
            (root / name).write_bytes(git("cat-file", "blob", oid))
            files.append(name)
        if "contract.cue" not in files:
            raise ValueError("native contract file missing at declared revision")
        (root / "cue.mod").mkdir()
        (root / "cue.mod/module.cue").write_bytes(git("cat-file", "blob", f"{revision}:cue.mod/module.cue"))
        env = {**os.environ, "CUE_REGISTRY": "none"}
        authority = subprocess.check_output(
            ["cue", "export", *files, "-e", "{id: contract.id, phase: contract.execution.phase}"],
            cwd=root, env=env,
        )
        if json.loads(authority) != {"id": "world.industrial-constraints", "phase": manifest["phase"]}:
            raise ValueError("native phase or domain differs at declared revision")
        payload = {"manifest": manifest, "evidence": evidence}
        qualified = subprocess.check_output(
            ["cue", "export", *files, "json:", "-", "-d",
             "{manifest: #EventWatchRunManifest, evidence: [...#EventWatchEvidenceRecord]}"],
            cwd=root, env=env, input=json.dumps(payload, allow_nan=False).encode(),
        )
        if json.loads(qualified) != payload:
            raise ValueError("incomplete manifest or evidence at declared native revision")
