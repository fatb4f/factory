"""Stage 3: Fail-closed CUE schema validation and verbatim span grounding checks."""

from __future__ import annotations

import json
from pathlib import Path
import subprocess
from typing import Any

from .config import ROOT
from .ingest import canonical_text


def _cue_vet(package_rel: str, definition: str, payload: dict[str, Any], root: Path = ROOT) -> None:
    """Validate a JSON payload strictly against a CUE definition."""
    encoded = (
        json.dumps(payload, indent=2, ensure_ascii=False, sort_keys=True, allow_nan=False) + "\n"
    ).encode("utf-8")
    proc = subprocess.run(
        ["cue", "vet", "-c", package_rel, "json:", "-", "-d", definition],
        cwd=root,
        input=encoded,
        capture_output=True,
    )
    if proc.returncode != 0:
        stderr = proc.stderr.decode("utf-8", errors="replace").strip()
        raise ValueError(
            f"CUE validation failed for {definition} ({package_rel}):\n{stderr}"
        )


def validate_activation_manifest(manifest: dict[str, Any], root: Path = ROOT) -> None:
    _cue_vet("./contracts/architecture", "#PipelineActivationManifest", manifest, root=root)


def validate_ingestion_batch(batch: dict[str, Any], root: Path = ROOT) -> None:
    _cue_vet("./contracts/architecture", "#IngestionBatch", batch, root=root)


def validate_extraction_bundle(bundle: dict[str, Any], root: Path = ROOT) -> None:
    _cue_vet("./contracts/architecture", "#NLPExtractionBundle", bundle, root=root)


def validate_poc_handoff_bundle(bundle: dict[str, Any], root: Path = ROOT) -> None:
    _cue_vet("./contracts/projects/engineering-pocs", "#POCHandoffBundle", bundle, root=root)


def validate_poc_candidate(candidate: dict[str, Any], root: Path = ROOT) -> None:
    _cue_vet("./contracts/projects/engineering-pocs", "#POCCandidateHandoff", candidate, root=root)


def validate_prototype_ready_promotion(promotion: dict[str, Any], root: Path = ROOT) -> None:
    _cue_vet("./contracts/projects/engineering-pocs", "#PrototypeReadyPromotionGate", promotion, root=root)


def verify_evidence_grounding(batch: dict[str, Any], bundle: dict[str, Any]) -> None:
    """Fail fast if any evidence span is ungrounded, mis-indexed, or mis-attributed."""
    raw_by_id = {item["rawID"]: item for item in batch["items"]}
    for signal in bundle["signals"]:
        for span in signal["evidence_spans"]:
            raw_id = span["rawID"]
            if raw_id not in raw_by_id:
                raise ValueError(
                    f"signal {signal['signalID']} references unknown rawID {raw_id!r}"
                )
            raw_item = raw_by_id[raw_id]
            if span["sourceURL"] != raw_item["sourceURL"]:
                raise ValueError(
                    f"signal {signal['signalID']} evidence span URL mismatch for {raw_id}"
                )
            text = canonical_text(raw_item["title"], raw_item["body"])
            start, end = span["charStart"], span["charEnd"]
            if start < 0 or end > len(text) or text[start:end] != span["quote"]:
                raise ValueError(
                    f"signal {signal['signalID']} evidence span quote is not verbatim at [{start}:{end}] of {raw_id}"
                )
