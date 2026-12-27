"""Stage 4: Gated handoff from validated NLP signals to projects/engineering-pocs."""

from __future__ import annotations

from hashlib import sha256
import json
from typing import Any

from .ingest import slugify

CONSTRAINT_TO_POC_MECHANISM = {
    "energy": "capacity-relief",
    "supply-chain": "substitution",
    "physical": "efficiency-improvement",
    "regulatory": "resilience-improvement",
    "deployment": "manufacturing-simplification",
    "workforce": "control-improvement",
}


def canonical_json_bytes(obj: Any) -> bytes:
    return (json.dumps(obj, indent=2, ensure_ascii=False, sort_keys=True, allow_nan=False) + "\n").encode("utf-8")


def _gap_annotations(gaps: list[dict[str, Any]], *, signal_id: str | None = None) -> list[dict[str, Any]]:
    annotations: list[dict[str, Any]] = []
    for gap in gaps:
        affects = gap.get("affectsSignalIDs", [])
        if signal_id is not None and affects and signal_id not in affects and gap["severity"] != "material":
            continue
        annotations.append({
            "gapID": gap["gapID"],
            "sourceDomain": gap["sourceDomainID"],
            "severity": gap["severity"],
            "description": gap["description"],
            # Material source-domain gaps remain visible so prototype-ready promotion
            # must explicitly adjudicate whether they invalidate the experiment rationale.
            "invalidatesRationale": gap["severity"] == "material" and gap["gapKind"] in (
                "source-unavailable", "source-inaccessible", "parse-error"
            ),
        })
    annotations.sort(key=lambda g: g["gapID"])
    return annotations


def build_poc_handoff_bundle(
    extraction: dict[str, Any],
) -> dict[str, Any]:
    """Produce a CUE-valid #POCHandoffBundle strictly enforcing engineering-pocs gates."""
    extraction_sha256 = sha256(canonical_json_bytes(extraction)).hexdigest()
    run_id = extraction["runID"]
    generated_at = extraction["generatedAt"]
    all_gaps = extraction.get("coverageGaps", [])

    candidates: list[dict[str, Any]] = []
    rejections: list[dict[str, Any]] = []

    for signal in extraction["signals"]:
        if signal["disposition"] != "poc-candidate":
            has_funding = "funding_or_capital_signal" in signal
            has_mech = "engineering_mechanism" in signal
            tech_constraints = [
                c for c in signal["reality_constraints"] if c["category"] != "capital-follow-through"
            ]
            if has_funding and not has_mech and not tech_constraints:
                reason = (
                    "Funding/capital demand signal present without an admitted engineering mechanism "
                    "or explicit industrial problem evidence; funding raises priority only."
                )
            elif not has_mech:
                reason = "Missing an admitted engineering mechanism from a non-discovery source."
            elif not tech_constraints:
                reason = "Missing explicit industrial reality constraint and choke-point evidence."
            else:
                reason = "Source leaf or grounding gate not eligible for POC candidate handoff."
            rejections.append({
                "signalID": signal["signalID"],
                "disposition": signal["disposition"],
                "reason": reason,
            })
            continue

        mech = signal["engineering_mechanism"]
        tech_constraints = [
            c for c in signal["reality_constraints"] if c["category"] != "capital-follow-through"
        ]
        primary_constraint = tech_constraints[0]
        poc_mechanism = CONSTRAINT_TO_POC_MECHANISM.get(
            primary_constraint["category"], "efficiency-improvement"
        )

        mech_spans = [s for s in signal["evidence_spans"] if s["field"] == "engineering_mechanism"]
        prob_spans = [
            s for s in signal["evidence_spans"] if s["field"] in ("reality_constraint", "choke_point")
        ]
        mech_quotes = sorted({s["quote"] for s in mech_spans})
        mech_urls = sorted({s["sourceURL"] for s in mech_spans})
        prob_quotes = sorted({s["quote"] for s in prob_spans})
        prob_urls = sorted({s["sourceURL"] for s in prob_spans})

        candidate_id = slugify(f"poc-{signal['signalID']}", 80)
        hypothesis_id = slugify(f"hyp-{signal['signalID']}", 80)
        stack_preview = ", ".join(mech["technicalStack"][:4])
        proposition = (
            f"Test whether {stack_preview} ({mech['surface']}) can measurably mitigate "
            f"{primary_constraint['chokePoint'].lower()} under bounded bench validation."
        )

        hypothesis: dict[str, Any] = {
            "id": hypothesis_id,
            "engineeringPath": {
                "domain": "world.engineering-signals",
                "snapshot": run_id,
                "record": signal["signalID"],
            },
            "industrialProblem": {
                "domain": "world.industrial-constraints",
                "snapshot": run_id,
                "record": f"{signal['signalID']}:{primary_constraint['category']}",
            },
            "proposition": proposition,
            "mechanism": poc_mechanism,
            "expectedLearning": [
                f"Quantify technical feasibility of {stack_preview} against {primary_constraint['chokePoint'].lower()}.",
                "Measure instrumentation accuracy, thermal/electrical safety margin, and integration complexity.",
            ],
            "falsifiers": [
                f"Bench prototype fails to achieve measurable improvement against {primary_constraint['chokePoint'].lower()} within bounded test envelope.",
                "Required components, compliance constraints, or failure modes invalidate deployment practicality.",
            ],
            "state": "proposed",
        }

        initiative_refs = [
            {"domain": f"world.{leaf}", "snapshot": run_id, "record": signal["signalID"]}
            for leaf in signal["leafIDs"]
            if leaf in ("canada-clean-energy", "canada-climate-readiness", "industrial-signals")
        ]
        if initiative_refs:
            hypothesis["initiativeDemand"] = initiative_refs

        cand_gaps = _gap_annotations(all_gaps, signal_id=signal["signalID"])
        has_material_gap = any(g["severity"] == "material" for g in cand_gaps)

        candidate: dict[str, Any] = {
            "schemaVersion": "factory.poc-candidate-handoff/v1",
            "candidateID": candidate_id,
            "sourceSignalID": signal["signalID"],
            "runID": run_id,
            "generatedAt": generated_at,
            "entryDisposition": "poc-candidate",
            "pocState": "proposed",
            "priorityScore": signal["priorityScore"],
            "hypothesis": hypothesis,
            "engineeringMechanism": {
                "summary": mech["summary"],
                "surface": mech["surface"],
                "technicalStack": mech["technicalStack"],
                "admittedBasis": mech["admittedEvidenceBasis"],
                "evidenceQuotes": mech_quotes,
                "sourceURLs": mech_urls,
            },
            "industrialProblemEvidence": {
                "chokePoint": primary_constraint["chokePoint"],
                "constraintCategory": primary_constraint["category"],
                "epistemicState": primary_constraint["epistemicState"],
                "evidenceQuotes": prob_quotes,
                "sourceURLs": prob_urls,
            },
            "coverageGaps": cand_gaps,
            "hasMaterialCoverageGap": has_material_gap,
            "boundedTestDraft": {
                "objective": f"Bounded bench validation of {stack_preview} targeting {primary_constraint['chokePoint'].lower()}.",
                "benchScope": "Offline bench instrumentation and fault-injection characterization prior to any field trial.",
                "successMetrics": [
                    "Reproducible telemetry capture under controlled load and thermal sweep",
                    "Documented pass/fail margin against stated falsifiers",
                ],
                "boundedDurationDays": 14,
                "materialsOrStack": mech["technicalStack"],
            },
        }

        if "funding_or_capital_signal" in signal:
            fund = signal["funding_or_capital_signal"]
            boost: dict[str, Any] = {
                "instrument": fund["instrument"],
                "priorityWeightOnly": True,
                "note": "Funding signal raises triage priority only; mechanism and industrial problem remain separately grounded.",
            }
            if fund.get("program"):
                boost["fundingProgram"] = fund["program"]
            if fund.get("amount") and fund["amount"]["currency"] == "CAD":
                boost["amountCAD"] = fund["amount"]["value"]
            candidate["priorityBoost"] = boost

        if "electronics-repurposing" in signal["themes"] or mech["surface"] in ("power-electronics", "sensing-controls"):
            candidate["downstreamContext"] = {
                "benchTrackRef": "monitoring/montreal-maker-resources (parallel bench prototyping & electronics repurposing track)",
                "grantEvidenceNotes": "Explicit proposition, bounded test, expected learning, and falsifiers remain reusable as SR&ED / Quebec student-grant evidence if promoted.",
            }

        candidates.append(candidate)

    candidates.sort(key=lambda c: (-c["priorityScore"], c["candidateID"]))
    rejections.sort(key=lambda r: r["signalID"])

    return {
        "schemaVersion": "factory.poc-handoff-bundle/v1",
        "runID": run_id,
        "generatedAt": generated_at,
        "sourceExtractionSHA256": extraction_sha256,
        "candidates": candidates,
        "rejectedForMissingMechanismOrProblem": rejections,
        "coverageGaps": _gap_annotations(all_gaps),
    }
