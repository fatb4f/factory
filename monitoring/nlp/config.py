"""CUE-backed configuration loader for monitoring/nlp."""

from __future__ import annotations

import json
from pathlib import Path
import subprocess
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
NLP_DIR = Path(__file__).resolve().parent


def load_activation_manifest(root: Path = ROOT) -> dict[str, Any]:
    """Export the CUE-validated 15-leaf activation and source manifest."""
    raw = subprocess.check_output(
        ["cue", "export", "./monitoring/nlp", "-e", "activation", "--out", "json"],
        cwd=root,
    )
    return json.loads(raw)


def index_sources(manifest: dict[str, Any]) -> dict[str, dict[str, Any]]:
    """Index declared source specs by source ID."""
    return {src["id"]: src for src in manifest["sources"]}


def wave1_leaf_ids(manifest: dict[str, Any]) -> list[str]:
    """Return ordered Wave-1 leaf identifiers."""
    return [leaf["leafID"] for leaf in manifest["leaves"] if leaf["wave"] == "wave-1"]
