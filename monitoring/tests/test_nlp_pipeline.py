"""Deterministic and adversarial qualification for the custom NLP monitoring stack."""

from __future__ import annotations

from copy import deepcopy
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

from monitoring.nlp.config import ROOT, index_sources, load_activation_manifest, wave1_leaf_ids
from monitoring.nlp.handoff import build_poc_handoff_bundle, canonical_json_bytes
from monitoring.nlp.ingest import parse_csv_grants, parse_rss_atom_feed
from monitoring.nlp.pipeline import (
    DEFAULT_POCS_DIR,
    DEFAULT_RESULTS_DIR,
    run_fixture,
    run_world_snapshot,
)
from monitoring.nlp.project_results import publish_nlp_run
from monitoring.nlp.validate import (
    validate_extraction_bundle,
    validate_ingestion_batch,
    validate_poc_handoff_bundle,
    validate_prototype_ready_promotion,
    verify_evidence_grounding,
)

NLP_DIR = ROOT / "monitoring/nlp"
FIXTURE = NLP_DIR / "fixtures/vertical_slice_quebec_grid_power.json"
VERTICAL_RUN = "20261227T060000Z"
WORLD_RUN = "20261127T153805Z"


class NLPPipelineQualification(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.manifest = load_activation_manifest()
        cls.batch, cls.extraction, cls.handoff = run_fixture(FIXTURE)

    def test_activation_manifest_covers_all_15_leaves_and_wave1(self):
        catalog = json.loads(subprocess.check_output(
            ["cue", "export", ".", "-e", "monitoringCatalog", "--out", "json"], cwd=ROOT
        ))
        catalog_ids = [leaf["id"] for leaf in catalog["leaves"]]
        manifest_ids = [leaf["leafID"] for leaf in self.manifest["leaves"]]
        self.assertEqual(len(catalog_ids), 15)
        self.assertEqual(set(catalog_ids), set(manifest_ids))
        self.assertEqual(
            set(wave1_leaf_ids(self.manifest)),
            {
                "industrial-signals",
                "industrial-constraints",
                "engineering-signals",
                "canada-clean-energy",
                "canada-climate-readiness",
                "financial-signals",
            },
        )

    def test_uv_packaging_profile_and_offline_lock(self):
        check_toml = subprocess.run(
            [sys.executable, "python-stack/project_to_toml.py", "check", "monitoring/nlp"],
            cwd=ROOT,
            capture_output=True,
            text=True,
        )
        self.assertEqual(check_toml.returncode, 0, check_toml.stderr)

        with TemporaryDirectory(prefix="nlp-packaging-") as scratch:
            root = Path(scratch)
            env = {
                k: v for k, v in os.environ.items()
                if not k.startswith("UV_") and k not in {"VIRTUAL_ENV", "CONDA_PREFIX"}
            }
            env.update(
                UV_CACHE_DIR=str(root / "cache"),
                UV_PROJECT_ENVIRONMENT=str(root / "venv"),
                XDG_CONFIG_HOME=str(root / "config"),
                XDG_CONFIG_DIRS=str(root / "system-config"),
            )
            for args in (("lock", "--check"), ("sync", "--locked")):
                proc = subprocess.run(
                    ["uv", *args, "--offline", "--no-python-downloads", "--python", sys.executable],
                    cwd=NLP_DIR,
                    env=env,
                    capture_output=True,
                    text=True,
                )
                self.assertEqual(proc.returncode, 0, proc.stderr)
            self.assertTrue((root / "venv" / "pyvenv.cfg").is_file())

    def test_vertical_slice_dedup_extraction_determinism_and_gating(self):
        batch2, extraction2, handoff2 = run_fixture(FIXTURE)
        self.assertEqual(canonical_json_bytes(self.batch), canonical_json_bytes(batch2))
        self.assertEqual(canonical_json_bytes(self.extraction), canonical_json_bytes(extraction2))
        self.assertEqual(canonical_json_bytes(self.handoff), canonical_json_bytes(handoff2))

        summary = self.extraction["summary"]
        self.assertEqual(summary["rawItemCount"], 5)
        self.assertEqual(summary["clusterCount"], 4)
        self.assertEqual(summary["deduplicatedCount"], 1)
        self.assertEqual(summary["pocCandidateCount"], 2)
        self.assertEqual(summary["materialGapCount"], 1)

        # Verify syndicated CNW item collapsed into authoritative Hydro-Quebec primary record.
        hq_cluster = next(
            c for c in self.extraction["clusters"] if c["clusterID"] == "cluster-raw-hq-substation-sic-pilot"
        )
        self.assertEqual(hq_cluster["primaryRawID"], "raw-hq-substation-sic-pilot")
        self.assertEqual(
            hq_cluster["memberRawIDs"],
            ["raw-hq-substation-sic-pilot", "raw-wire-hq-substation-syndicated"],
        )
        self.assertEqual(hq_cluster["sourceCount"], 2)

        signals_by_id = {s["signalID"]: s for s in self.extraction["signals"]}
        hq_sig = signals_by_id["sig-raw-hq-substation-sic-pilot"]
        self.assertEqual(hq_sig["disposition"], "poc-candidate")
        self.assertTrue(hq_sig["funding_or_capital_signal"]["priorityWeightOnly"])
        self.assertEqual(hq_sig["funding_or_capital_signal"]["amount"]["value"], 4_800_000.0)
        self.assertIn("SiC MOSFET", hq_sig["engineering_mechanism"]["technicalStack"])
        self.assertGreaterEqual(len(hq_sig["reality_constraints"]), 2)
        self.assertIn("grid-power", hq_sig["themes"])

        recyc_sig = signals_by_id["sig-raw-recyc-qc-power-module-diagnostics"]
        self.assertEqual(recyc_sig["disposition"], "poc-candidate")
        self.assertEqual(recyc_sig["engineering_mechanism"]["surface"], "electronics-repurposing")
        self.assertIn("electronics-repurposing", recyc_sig["themes"])

        # Funding-only signal must NEVER enter poc-candidate.
        fcm_sig = signals_by_id["sig-raw-fcm-municipal-adaptation-grant"]
        self.assertEqual(fcm_sig["disposition"], "track")
        self.assertNotIn("engineering_mechanism", fcm_sig)

        # Discovery-only rumor must NEVER mint an admitted engineering mechanism.
        rumor_sig = signals_by_id["sig-raw-wire-unverified-battery-rumor"]
        self.assertEqual(rumor_sig["disposition"], "investigate")
        self.assertNotIn("engineering_mechanism", rumor_sig)

        # Verify gated handoff strictly enforces proposed poc-candidate entry + gap annotation.
        self.assertEqual(len(self.handoff["candidates"]), 2)
        for cand in self.handoff["candidates"]:
            self.assertEqual(cand["entryDisposition"], "poc-candidate")
            self.assertEqual(cand["pocState"], "proposed")
            self.assertEqual(cand["hypothesis"]["state"], "proposed")
            self.assertTrue(cand["hasMaterialCoverageGap"])
            self.assertIn(
                "gap-financial-signals-unregistered-universe",
                [g["gapID"] for g in cand["coverageGaps"]],
            )
            if "priorityBoost" in cand:
                self.assertTrue(cand["priorityBoost"]["priorityWeightOnly"])

        rejected_ids = {r["signalID"] for r in self.handoff["rejectedForMissingMechanismOrProblem"]}
        self.assertEqual(
            rejected_ids,
            {"sig-raw-fcm-municipal-adaptation-grant", "sig-raw-wire-unverified-battery-rumor"},
        )

    def test_real_world_manifests_20261127_and_published_artifacts_integrity(self):
        world_batch, world_extraction, world_handoff = run_world_snapshot(WORLD_RUN)
        self.assertEqual(world_extraction["summary"]["rawItemCount"], 6)
        self.assertEqual(world_extraction["summary"]["clusterCount"], 5)
        self.assertEqual(world_extraction["summary"]["deduplicatedCount"], 1)
        self.assertEqual(world_extraction["summary"]["materialGapCount"], 1)

        # Cross-domain deduplication collapses NRCan CDCL appearing in both
        # industrial-signals and industrial-constraints without collapsing the
        # two distinct Ontario clean-energy projects sharing one DIGITAL URL.
        cdcl_cluster = next(
            c for c in world_extraction["clusters"] if "cdcl-nwt" in c["clusterID"]
        )
        self.assertEqual(cdcl_cluster["dedupMethod"], "url-canonical")
        self.assertEqual(cdcl_cluster["sourceCount"], 2)

        ontario_clusters = [
            c for c in world_extraction["clusters"] if "ontario" in c["clusterID"]
        ]
        self.assertEqual(len(ontario_clusters), 2)

        # Verify committed published artifacts in monitoring/results/nlp-pipeline/
        # and projects/engineering-pocs/candidates/ match fresh runs byte-for-byte.
        index_path = DEFAULT_RESULTS_DIR / "index.json"
        self.assertTrue(index_path.is_file())
        index = json.loads(index_path.read_text(encoding="utf-8"))
        self.assertEqual(index["latest"], VERTICAL_RUN)
        self.assertEqual(set(index["runs"]), {WORLD_RUN, VERTICAL_RUN})

        for run_id, digests in index["runs"].items():
            for ext in ("json", "md"):
                artifact = DEFAULT_RESULTS_DIR / f"{run_id}.{ext}"
                self.assertTrue(artifact.is_file(), f"missing {artifact}")
                self.assertEqual(sha256(artifact.read_bytes()).hexdigest(), digests[ext])

        for run_id, expected_handoff in ((WORLD_RUN, world_handoff), (VERTICAL_RUN, self.handoff)):
            poc_file = DEFAULT_POCS_DIR / f"{run_id}-poc-candidates.json"
            self.assertTrue(poc_file.is_file(), f"missing {poc_file}")
            self.assertEqual(poc_file.read_bytes(), canonical_json_bytes(expected_handoff))

        # Test isolated publish round-trip into a temporary directory.
        with TemporaryDirectory(prefix="nlp-publish-") as tmp:
            out_results = Path(tmp) / "results"
            out_pocs = Path(tmp) / "pocs"
            written = publish_nlp_run(out_results, out_pocs, self.batch, self.extraction, self.handoff)
            self.assertEqual(
                written["pocs_json"].read_bytes(),
                (DEFAULT_POCS_DIR / f"{VERTICAL_RUN}-poc-candidates.json").read_bytes(),
            )
            self.assertEqual(
                written["results_json"].read_bytes(),
                (DEFAULT_RESULTS_DIR / f"{VERTICAL_RUN}.json").read_bytes(),
            )

    def test_rss_atom_and_csv_connectors_validate_against_cue(self):
        sources = index_sources(self.manifest)
        rss_xml = """<?xml version="1.0" encoding="UTF-8"?>
        <rss version="2.0"><channel><title>NRCan</title>
          <item>
            <title>NRCan announces SiC MOSFET transformer pilot</title>
            <link>https://www.canada.ca/en/nrcan/news/sic-pilot</link>
            <description>Natural Resources Canada funds a SiC MOSFET pilot addressing substation thermal overload.</description>
            <pubDate>2026-12-20</pubDate>
          </item>
        </channel></rss>"""
        rss_items = parse_rss_atom_feed(rss_xml, sources["nrcan-industrial-news"], "2026-12-27T06:00:00Z")
        self.assertEqual(len(rss_items), 1)

        csv_text = (
            "recipient_legal_name,prog_name_en,agreement_value,description_en,url,agreement_start_date\n"
            "Boreal Grid Technologies Inc.,Clean Energy Innovation Program,2500000,"
            "Bench prototype for STM32 harmonic sensing.,https://search.open.canada.ca/grants/123,2026-12-21\n"
        )
        csv_items = parse_csv_grants(csv_text, sources["gc-grants-bulk"], "2026-12-27T06:00:00Z")
        self.assertEqual(len(csv_items), 1)

        batch = {
            "schemaVersion": "factory.nlp-ingestion/v1",
            "runID": "20261227T070000Z",
            "capturedAt": "2026-12-27T07:00:00Z",
            "attempts": [
                {
                    "sourceID": "gc-grants-bulk",
                    "channel": "awards",
                    "connector": "csv-bulk",
                    "attemptedAt": "2026-12-27T07:00:00Z",
                    "outcome": "acquired",
                    "itemCount": 1,
                },
                {
                    "sourceID": "nrcan-industrial-news",
                    "channel": "nrcan",
                    "connector": "fixture-bundle",
                    "attemptedAt": "2026-12-27T07:00:00Z",
                    "outcome": "acquired",
                    "itemCount": 1,
                },
            ],
            "items": rss_items + csv_items,
            "coverageGaps": [],
        }
        validate_ingestion_batch(batch)

    def test_adversarial_funding_only_cannot_become_poc_candidate(self):
        tampered = deepcopy(self.extraction)
        fcm = next(s for s in tampered["signals"] if s["signalID"] == "sig-raw-fcm-municipal-adaptation-grant")
        fcm["disposition"] = "poc-candidate"
        tampered["summary"]["pocCandidateCount"] += 1
        with self.assertRaises(ValueError):
            validate_extraction_bundle(tampered)

    def test_adversarial_funding_priority_weight_locked_true(self):
        tampered = deepcopy(self.extraction)
        hq = next(s for s in tampered["signals"] if s["signalID"] == "sig-raw-hq-substation-sic-pilot")
        hq["funding_or_capital_signal"]["priorityWeightOnly"] = False
        with self.assertRaises(ValueError):
            validate_extraction_bundle(tampered)

    def test_adversarial_ungrounded_or_missing_evidence_spans_rejected(self):
        tampered = deepcopy(self.extraction)
        tampered["signals"][0]["evidence_spans"][0]["quote"] = "fabricated non-verbatim quote"
        with self.assertRaisesRegex(ValueError, "not verbatim"):
            verify_evidence_grounding(self.batch, tampered)

        empty_spans = deepcopy(self.extraction)
        empty_spans["signals"][0]["evidence_spans"] = []
        with self.assertRaises(ValueError):
            validate_extraction_bundle(empty_spans)

    def test_adversarial_failed_ingestion_requires_coverage_gap(self):
        tampered = deepcopy(self.batch)
        tampered["coverageGaps"] = []
        with self.assertRaises(ValueError):
            validate_ingestion_batch(tampered)

    def test_adversarial_handoff_cannot_bypass_proposed_or_hide_material_gaps(self):
        tampered_state = deepcopy(self.handoff)
        tampered_state["candidates"][0]["pocState"] = "prototype-ready"
        with self.assertRaises(ValueError):
            validate_poc_handoff_bundle(tampered_state)

        tampered_hyp = deepcopy(self.handoff)
        tampered_hyp["candidates"][0]["hypothesis"]["state"] = "prototype-ready"
        with self.assertRaises(ValueError):
            validate_poc_handoff_bundle(tampered_hyp)

        tampered_gap_flag = deepcopy(self.handoff)
        tampered_gap_flag["candidates"][0]["hasMaterialCoverageGap"] = False
        with self.assertRaises(ValueError):
            validate_poc_handoff_bundle(tampered_gap_flag)

        tampered_boost = deepcopy(self.handoff)
        tampered_boost["candidates"][0]["priorityBoost"]["priorityWeightOnly"] = False
        with self.assertRaises(ValueError):
            validate_poc_handoff_bundle(tampered_boost)

    def test_prototype_ready_promotion_gate_enforces_bounded_test_falsifiers_and_gaps(self):
        cand = self.handoff["candidates"][0]
        promoted_hyp = deepcopy(cand["hypothesis"])
        promoted_hyp["state"] = "prototype-ready"
        promotion = {
            "schemaVersion": "factory.poc-prototype-ready-gate/v1",
            "candidateID": cand["candidateID"],
            "promotedAt": "2026-12-27T08:00:00Z",
            "hypothesis": promoted_hyp,
            "boundedTest": cand["boundedTestDraft"],
            "coverageGaps": [
                {**g, "invalidatesRationale": False} for g in cand["coverageGaps"]
            ],
            "reviewerDecision": {
                "hypothesis": promoted_hyp["id"],
                "decision": "admit",
                "reasons": ["Admitted mechanism, explicit industrial bottleneck, and bounded 14-day bench test."],
            },
            "grantEvidencePackage": {
                "technicalUncertainty": "Thermal and harmonic response of SiC inverter sensing under urban feeder imbalance.",
                "systematicInvestigation": "Controlled 14-day bench load-sweep with repeatable calibration telemetry.",
                "advancementClaim": "Demonstrate low-cost retrofit telemetry accuracy within +/-2% under winter peak profiles.",
            },
        }
        validate_prototype_ready_promotion(promotion)

        # Reject if a coverage gap invalidates the experiment rationale.
        invalidated = deepcopy(promotion)
        invalidated["coverageGaps"][0]["invalidatesRationale"] = True
        with self.assertRaises(ValueError):
            validate_prototype_ready_promotion(invalidated)

        # Reject if boundedTest or falsifiers are missing.
        no_test = deepcopy(promotion)
        del no_test["boundedTest"]
        with self.assertRaises(ValueError):
            validate_prototype_ready_promotion(no_test)

        no_falsifiers = deepcopy(promotion)
        no_falsifiers["hypothesis"]["falsifiers"] = []
        with self.assertRaises(ValueError):
            validate_prototype_ready_promotion(no_falsifiers)

        # Reject if reviewer decision is not "admit".
        rejected_decision = deepcopy(promotion)
        rejected_decision["reviewerDecision"]["decision"] = "reject"
        with self.assertRaises(ValueError):
            validate_prototype_ready_promotion(rejected_decision)

    def test_handoff_builder_matches_pipeline_output(self):
        rebuilt = build_poc_handoff_bundle(self.extraction)
        validate_poc_handoff_bundle(rebuilt)
        self.assertEqual(rebuilt, self.handoff)


if __name__ == "__main__":
    unittest.main()
