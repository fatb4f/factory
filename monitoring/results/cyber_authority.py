"""Vet a Cyber seal against its original committed CUE module and task binding."""
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

from .project import decode, encode, retained_git

PROFILE = "contracts/workers/upstream-monitor/profiles_cyber_incidents"
PROCEDURE = "projects/cyber-incidents/.agents/AGENTS.md"
REPLAY = f'''package factory

import native "github.com/fatb4f/factory/{PROFILE}:cyberwatch"

#Replay: {{
    _task: tasks["projects.cyber-incidents.upstream-monitor"] & {{
        id: native.profile.task
        agent: "{PROCEDURE}"
        authority: "{PROFILE}/contract.cue"
        enabled: true
    }}
    sources: native.sources
    manifest: native.#Manifest
    evidence: native.#RunEvidence
    pointer: native.#Pointer
}}
'''


def declared_sources(revision, manifest, evidence, pointer):
    required = {"registry.cue", "cue.mod/module.cue", "contracts/unit.cue", PROCEDURE,
                "contracts/workers/upstream-monitor/contract.cue", f"{PROFILE}/contract.cue",
                f"{PROFILE}/sources.cue"}
    listing = retained_git("ls-tree", "-r", "-z", revision, "--", *sorted(required), PROFILE)
    with TemporaryDirectory() as temp:
        root = Path(temp)
        present = set()
        for entry in listing.split(b"\0"):
            if not entry:
                continue
            metadata, name = entry.decode().split("\t", 1)
            path = Path(name)
            if name not in required and (path.parent.as_posix() != PROFILE or path.suffix != ".cue"):
                continue
            mode, kind, oid = metadata.split()
            if mode != "100644" or kind != "blob":
                raise ValueError("unexpected declared Cyber authority object")
            destination = root / path
            destination.parent.mkdir(parents=True, exist_ok=True)
            destination.write_bytes(retained_git("cat-file", "blob", oid))
            present.add(name)
        if not required <= present:
            raise ValueError("declared Cyber revision lacks the registered authority or procedure")
        (root / "replay.cue").write_text(REPLAY)
        inputs = {"manifest": manifest, "evidence": evidence, "pointer": pointer}
        raw = subprocess.check_output(["cue", "export", "registry.cue", "replay.cue", "json:", "-", "-d", "#Replay"],
            cwd=root, env={**os.environ, "CUE_REGISTRY": "none"}, input=encode(inputs))
    checked = decode(raw)
    if any(checked[key] != value for key, value in inputs.items()):
        raise ValueError("incomplete historical Cyber evidence")
    return checked["sources"]
