"""Deterministic JSON/Markdown projection for monitoring/results/nlp-pipeline and engineering-pocs."""

from __future__ import annotations

from hashlib import sha256
import json
from pathlib import Path
from typing import Any

from .handoff import canonical_json_bytes


def render_extraction_markdown(
    batch: dict[str, Any],
    extraction: dict[str, Any],
    handoff: dict[str, Any],
) -> bytes:
    summary = extraction["summary"]
    lines = [
        f"# NLP Monitoring Run · {extraction['runID']}",
        "",
        f"Generated `{extraction['generatedAt']}` · Pipeline `{extraction['pipelineVersion']}` · Active wave `{extraction['activeWave']}`",
        "",
        f"Active leaves: {', '.join(f'`{leaf}`' for leaf in extraction['activeLeaves'])}",
        "",
        "## Pipeline summary",
        "",
        "| Metric | Count |",
        "| --- | ---: |",
        f"| Raw items ingested | {summary['rawItemCount']} |",
        f"| Canonical event clusters | {summary['clusterCount']} |",
        f"| Deduplicated syndication items | {summary['deduplicatedCount']} |",
        f"| Validated NLP signals | {summary['signalCount']} |",
        f"| Gated `poc-candidate` hypotheses | {summary['pocCandidateCount']} |",
        f"| Material coverage gaps | {summary['materialGapCount']} |",
        "",
        "## Ingestion attempts",
        "",
        "| Source | Connector | Outcome | Items |",
        "| --- | --- | --- | ---: |",
    ]
    for att in batch["attempts"]:
        lines.append(f"| `{att['sourceID']}` | `{att['connector']}` | `{att['outcome']}` | {att['itemCount']} |")

    lines.extend(["", "## Extracted signals", ""])
    for sig in extraction["signals"]:
        lines.append(f"### `{sig['signalID']}` ({sig['disposition']} · priority {sig['priorityScore']})")
        lines.append("")
        lines.append(f"- **Headline:** {sig['headline']}")
        lines.append(f"- **Leaves:** {', '.join(f'`{l}`' for l in sig['leafIDs'])}")
        lines.append(f"- **Themes:** {', '.join(f'`{t}`' for t in sig['themes'])}")
        entities = ", ".join(f"{e['name']} ({e['role']})" for e in sig["entities"])
        lines.append(f"- **Entities:** {entities}")
        if "funding_or_capital_signal" in sig:
            fund = sig["funding_or_capital_signal"]
            amt_str = ""
            if "amount" in fund:
                amt_str = f" · {fund['amount']['currency']} {fund['amount']['value']:,.2f}"
            prog = f" · {fund['program']}" if "program" in fund else ""
            lines.append(f"- **Funding / Capital Signal (priority weight only):** `{fund['instrument']}`{amt_str}{prog} (`{fund['followThroughStage']}`)")
        if "engineering_mechanism" in sig:
            mech = sig["engineering_mechanism"]
            lines.append(f"- **Engineering Mechanism (`{mech['surface']}`, `{mech['pilotStage']}`):** {mech['summary']}")
            lines.append(f"  - Technical stack: {', '.join(mech['technicalStack'])}")
        if sig["choke_points"]:
            lines.append(f"- **Reality Constraints / Choke Points:** {'; '.join(sig['choke_points'])}")
        lines.append(f"- **Grounded Evidence Spans:** {len(sig['evidence_spans'])} verbatim spans")
        lines.append("")

    lines.extend(["## Coverage gaps", ""])
    if not extraction["coverageGaps"]:
        lines.append("None.")
    else:
        for gap in extraction["coverageGaps"]:
            lines.append(f"- **`{gap['gapID']}`** (`{gap['severity']}`, `{gap['gapKind']}`, leaf `{gap['leafID']}`): {gap['description']}")

    lines.extend(["", "## Gated handoff to `projects/engineering-pocs`", ""])
    lines.append(f"- Promoted strictly as `poc-candidate` (`proposed`): **{len(handoff['candidates'])}**")
    lines.append(f"- Held back (missing mechanism or industrial problem): **{len(handoff['rejectedForMissingMechanismOrProblem'])}**")
    for rej in handoff["rejectedForMissingMechanismOrProblem"]:
        lines.append(f"  - `{rej['signalID']}` (`{rej['disposition']}`): {rej['reason']}")
    lines.append("")
    return ("\n".join(lines) + "\n").encode("utf-8")


def render_poc_candidates_markdown(handoff: dict[str, Any]) -> bytes:
    lines = [
        f"# Engineering POC Candidates · Run `{handoff['runID']}`",
        "",
        "> **Semantic gate (`projects/engineering-pocs/.agents/AGENTS.md`):** "
        "All entries below enter strictly as `poc-candidate` hypotheses (`state: proposed`). "
        "Funding and initiative demand raise priority only and never substitute for an admitted "
        "engineering mechanism and explicit industrial problem evidence. Promotion to `prototype-ready` "
        "remains gated on explicit proposition, bounded test, expected learning, falsifiers, "
        "reviewer admission, and absence of rationale-invalidating coverage gaps.",
        "",
        f"- Generated: `{handoff['generatedAt']}`",
        f"- Source NLP extraction SHA-256: `{handoff['sourceExtractionSHA256']}`",
        f"- Candidate count: `{len(handoff['candidates'])}`",
        f"- Held back by gate: `{len(handoff['rejectedForMissingMechanismOrProblem'])}`",
        "",
    ]

    for cand in handoff["candidates"]:
        hyp = cand["hypothesis"]
        mech = cand["engineeringMechanism"]
        prob = cand["industrialProblemEvidence"]
        lines.extend([
            f"## `{cand['candidateID']}` (priority {cand['priorityScore']})",
            "",
            f"- **Entry disposition:** `{cand['entryDisposition']}` · **POC state:** `{cand['pocState']}`",
            f"- **Material coverage gap present:** `{str(cand['hasMaterialCoverageGap']).lower()}`",
            f"- **Proposition:** {hyp['proposition']}",
            f"- **POC Mechanism:** `{hyp['mechanism']}`",
            f"- **Engineering Mechanism (`{mech['surface']}`, `{mech['admittedBasis']}`):** {mech['summary']}",
            f"- **Technical Stack:** {', '.join(mech['technicalStack'])}",
            f"- **Industrial Problem (`{prob['constraintCategory']}`, `{prob['epistemicState']}`):** {prob['chokePoint']}",
        ])
        if "priorityBoost" in cand:
            boost = cand["priorityBoost"]
            amt = f" · CAD {boost['amountCAD']:,.2f}" if "amountCAD" in boost else ""
            prog = f" ({boost['fundingProgram']})" if "fundingProgram" in boost else ""
            lines.append(f"- **Priority Weight Boost Only:** `{boost['instrument']}`{amt}{prog}")
        lines.append("- **Expected Learning:**")
        for item in hyp["expectedLearning"]:
            lines.append(f"  - {item}")
        lines.append("- **Falsifiers:**")
        for item in hyp["falsifiers"]:
            lines.append(f"  - {item}")
        if cand["coverageGaps"]:
            lines.append("- **Annotated Coverage Gaps:**")
            for gap in cand["coverageGaps"]:
                lines.append(
                    f"  - `{gap['gapID']}` (`{gap['severity']}`, invalidatesRationale=`{str(gap['invalidatesRationale']).lower()}`): {gap['description']}"
                )
        lines.append("")

    if handoff["rejectedForMissingMechanismOrProblem"]:
        lines.extend(["## Signals held back by semantic gate", ""])
        for rej in handoff["rejectedForMissingMechanismOrProblem"]:
            lines.append(f"- `{rej['signalID']}` (`{rej['disposition']}`): {rej['reason']}")
        lines.append("")

    return ("\n".join(lines) + "\n").encode("utf-8")


def publish_nlp_run(
    results_dir: Path,
    pocs_dir: Path,
    batch: dict[str, Any],
    extraction: dict[str, Any],
    handoff: dict[str, Any],
) -> dict[str, Path]:
    """Deterministically write run-addressed NLP results and gated POC candidates."""
    run_id = extraction["runID"]
    results_dir.mkdir(parents=True, exist_ok=True)
    pocs_dir.mkdir(parents=True, exist_ok=True)

    envelope = {
        "schemaVersion": "factory.nlp-run-artifact/v1",
        "runID": run_id,
        "generatedAt": extraction["generatedAt"],
        "ingestion": batch,
        "extraction": extraction,
        "handoffSummary": {
            "candidateCount": len(handoff["candidates"]),
            "rejectedCount": len(handoff["rejectedForMissingMechanismOrProblem"]),
            "sourceExtractionSHA256": handoff["sourceExtractionSHA256"],
        },
    }
    json_bytes = canonical_json_bytes(envelope)
    md_bytes = render_extraction_markdown(batch, extraction, handoff)

    json_path = results_dir / f"{run_id}.json"
    md_path = results_dir / f"{run_id}.md"
    json_path.write_bytes(json_bytes)
    md_path.write_bytes(md_bytes)

    index_path = results_dir / "index.json"
    runs: dict[str, dict[str, str]] = {}
    if index_path.is_file():
        existing = json.loads(index_path.read_text(encoding="utf-8"))
        runs = dict(existing.get("runs", {}))
    runs[run_id] = {
        "json": sha256(json_path.read_bytes()).hexdigest(),
        "md": sha256(md_path.read_bytes()).hexdigest(),
    }
    index_payload = {"latest": max(runs), "runs": runs}
    index_path.write_bytes(canonical_json_bytes(index_payload))

    poc_json_path = pocs_dir / f"{run_id}-poc-candidates.json"
    poc_md_path = pocs_dir / "README.md"
    poc_json_path.write_bytes(canonical_json_bytes(handoff))
    poc_md_path.write_bytes(render_poc_candidates_markdown(handoff))

    return {
        "results_json": json_path,
        "results_md": md_path,
        "results_index": index_path,
        "pocs_json": poc_json_path,
        "pocs_md": poc_md_path,
    }
