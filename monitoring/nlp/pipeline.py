"""End-to-end 4-stage CUE-validated NLP monitoring pipeline orchestrator and CLI."""

from __future__ import annotations

import argparse
from pathlib import Path
import sys
from typing import Any

from . import PIPELINE_VERSION
from .config import ROOT, index_sources, load_activation_manifest, wave1_leaf_ids
from .dedup import cluster_raw_items
from .extract import extract_signal_record
from .handoff import build_poc_handoff_bundle, canonical_json_bytes
from .ingest import ingest_fixture_bundle, ingest_world_manifests
from .project_results import publish_nlp_run
from .validate import (
    validate_activation_manifest,
    validate_extraction_bundle,
    validate_ingestion_batch,
    validate_poc_handoff_bundle,
    verify_evidence_grounding,
)

DEFAULT_RESULTS_DIR = ROOT / "monitoring/results/nlp-pipeline"
DEFAULT_POCS_DIR = ROOT / "projects/engineering-pocs/candidates"


def run_pipeline_from_batch(
    batch: dict[str, Any],
    manifest: dict[str, Any],
    *,
    root: Path = ROOT,
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Run Stages 2–4 on an ingested batch with fail-closed CUE validation."""
    validate_activation_manifest(manifest, root=root)
    validate_ingestion_batch(batch, root=root)

    source_specs = index_sources(manifest)
    leaf_activation = {leaf["leafID"]: leaf for leaf in manifest["leaves"]}
    items_by_id = {item["rawID"]: item for item in batch["items"]}

    clusters = cluster_raw_items(batch["items"])
    coverage_gaps = [dict(g) for g in batch["coverageGaps"]]
    material_gap_ids = [g["gapID"] for g in coverage_gaps if g["severity"] == "material"]

    signals: list[dict[str, Any]] = []
    for cluster in clusters:
        sig = extract_signal_record(
            cluster,
            items_by_id,
            source_specs,
            leaf_activation,
            run_id=batch["runID"],
            run_gap_ids=material_gap_ids,
        )
        signals.append(sig)

    signals.sort(key=lambda s: (-s["priorityScore"], s["signalID"]))

    # Annotate coverage gaps with affected signal IDs where applicable.
    for gap in coverage_gaps:
        if gap["severity"] == "material":
            gap["affectsSignalIDs"] = sorted(
                sig["signalID"] for sig in signals if gap["gapID"] in sig["coverageGapIDs"]
            )

    raw_count = len(batch["items"])
    cluster_count = len(clusters)
    poc_count = sum(1 for sig in signals if sig["disposition"] == "poc-candidate")
    mat_gap_count = sum(1 for g in coverage_gaps if g["severity"] == "material")

    extraction: dict[str, Any] = {
        "schemaVersion": "factory.nlp-extraction/v1",
        "runID": batch["runID"],
        "generatedAt": batch["capturedAt"],
        "pipelineVersion": PIPELINE_VERSION,
        "activeWave": "wave-1",
        "activeLeaves": wave1_leaf_ids(manifest),
        "clusters": clusters,
        "signals": signals,
        "coverageGaps": coverage_gaps,
        "summary": {
            "rawItemCount": raw_count,
            "clusterCount": cluster_count,
            "deduplicatedCount": raw_count - cluster_count,
            "signalCount": len(signals),
            "pocCandidateCount": poc_count,
            "materialGapCount": mat_gap_count,
        },
    }

    validate_extraction_bundle(extraction, root=root)
    verify_evidence_grounding(batch, extraction)

    handoff = build_poc_handoff_bundle(extraction)
    validate_poc_handoff_bundle(handoff, root=root)

    return extraction, handoff


def run_fixture(
    fixture_path: Path,
    *,
    run_id: str | None = None,
    captured_at: str | None = None,
    root: Path = ROOT,
) -> tuple[dict[str, Any], dict[str, Any], dict[str, Any]]:
    manifest = load_activation_manifest(root=root)
    batch = ingest_fixture_bundle(fixture_path, manifest, run_id=run_id, captured_at=captured_at)
    extraction, handoff = run_pipeline_from_batch(batch, manifest, root=root)
    return batch, extraction, handoff


def run_world_snapshot(
    world_run_id: str,
    *,
    root: Path = ROOT,
) -> tuple[dict[str, Any], dict[str, Any], dict[str, Any]]:
    manifest = load_activation_manifest(root=root)
    batch = ingest_world_manifests(world_run_id, manifest, root=root)
    extraction, handoff = run_pipeline_from_batch(batch, manifest, root=root)
    return batch, extraction, handoff


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    source_group = parser.add_mutually_exclusive_group(required=True)
    source_group.add_argument("--fixture", type=Path, help="Path to a raw ingestion fixture JSON bundle")
    source_group.add_argument("--world-run", help="Retained world/<leaf>/runs/<run-id> identifier")
    parser.add_argument("--run-id", help="Override runID for fixture runs")
    parser.add_argument("--captured-at", help="Override capturedAt RFC3339 timestamp for fixture runs")
    parser.add_argument("--publish", action="store_true", help="Write deterministic results and POC candidates")
    parser.add_argument("--out-results", type=Path, default=DEFAULT_RESULTS_DIR)
    parser.add_argument("--out-pocs", type=Path, default=DEFAULT_POCS_DIR)
    args = parser.parse_args(argv)

    if args.fixture:
        batch, extraction, handoff = run_fixture(
            args.fixture, run_id=args.run_id, captured_at=args.captured_at
        )
    else:
        batch, extraction, handoff = run_world_snapshot(args.world_run)

    if args.publish:
        written = publish_nlp_run(args.out_results, args.out_pocs, batch, extraction, handoff)
        summary = {
            "runID": extraction["runID"],
            "summary": extraction["summary"],
            "written": {k: str(v.relative_to(ROOT)) if v.is_relative_to(ROOT) else str(v) for k, v in written.items()},
        }
        sys.stdout.buffer.write(canonical_json_bytes(summary))
    else:
        sys.stdout.buffer.write(canonical_json_bytes({
            "ingestion": batch,
            "extraction": extraction,
            "handoff": handoff,
        }))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
