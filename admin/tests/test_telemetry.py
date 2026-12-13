"""Exercise the closed metric projection and optional inference metadata."""

import itertools
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

ROOT = Path(__file__).resolve().parents[2]
CONTRACTS = "./admin/contracts"
sys.path.insert(0, str(ROOT / "admin/scripts"))
from telemetry import CAPABILITIES, DISPOSITIONS, check_registry, export_registry, metrics


def vet(definition, data):
    return subprocess.run(
        ["cue", "vet", "-c", CONTRACTS, "-d", definition, "json:", "-"], cwd=ROOT,
        input=json.dumps(data), text=True, capture_output=True,
    )


class TelemetryTests(unittest.TestCase):
    def test_projection_matches_closed_registry(self):
        contract = json.loads(subprocess.check_output(
            ["cue", "export", CONTRACTS, "-e", "telemetry"], cwd=ROOT
        ))
        self.assertFalse(contract["provesConvergence"])
        self.assertNotIn("dependencies", contract["manifest"])
        group, = contract["model"]["groups"]
        self.assertEqual(group["instrument"], "counter")
        self.assertEqual({
            attr["id"]: {member["value"] for member in attr["type"]["members"]}
            for attr in group["attributes"]
        }, {
            "factory.admin.capability": set(CAPABILITIES),
            "factory.admin.disposition": set(DISPOSITIONS),
        })
        pairs = list(itertools.product(CAPABILITIES, DISPOSITIONS))
        result = metrics(pairs * 2)
        self.assertEqual(result["name"], group["metric_name"])
        self.assertEqual(result["unit"], group["unit"])
        self.assertEqual(len(result["points"]), 12)
        self.assertTrue(all(p["value"] == 2 for p in result["points"]))
        self.assertEqual(metrics([])["points"], [])
        self.assertEqual(metrics(pairs[::-1] * 2), result)
        valid = vet("#AdminMetrics", result)
        self.assertEqual(valid.returncode, 0, valid.stderr)

    def test_uneven_counters_replay_and_reject_fabricated_agreement(self):
        pairs = [("pyproject", "agreement"), ("uv-lock", "confirmed-drift"),
                 ("uv-lock", "confirmed-drift"), ("lock-freshness", "missing-evidence")]
        case = {"labels": [
            {"factory.admin.capability": a, "factory.admin.disposition": b} for a, b in pairs
        ], "snapshot": metrics(pairs)}
        valid = vet("#AdminMetricProjection", case)
        self.assertEqual(valid.returncode, 0, valid.stderr)
        case["snapshot"] = metrics([(cap, "agreement") for cap, _ in pairs])
        self.assertNotEqual(vet("#AdminMetricProjection", case).returncode, 0)

    def test_invalid_dimensions_never_echo_private_text(self):
        for bad in [("secret", "agreement"), ("pyproject", "secret"), ("pyproject", "admitted"),
                    ("pyproject", "agreement", "secret"), {"secret": 1}, (None, "agreement")]:
            with self.subTest(bad=bad), self.assertRaisesRegex(ValueError, "^Invalid admin telemetry dimensions$"):
                metrics([bad])

    def test_metric_shape_rejects_metadata_and_duplicate_series(self):
        result = metrics([("uv-lock", "confirmed-drift")])
        point, = result["points"]
        labels = point["attributes"]
        self.assertEqual(labels["factory.admin.disposition"], "confirmed-drift")
        for bad in [
            result | {"path": "/private/test"},
            result | {"points": [point, point]},
            result | {"points": [point | {"value": 0}]},
            result | {"points": [point | {"evidence": "id"}]},
            result | {"points": [point | {"attributes": labels | {"session.id": "id"}}]},
            result | {"points": [point | {"attributes": labels | {"factory.admin.capability": "other"}}]},
        ]:
            with self.subTest(bad=bad):
                self.assertNotEqual(vet("#AdminMetrics", bad).returncode, 0)

    def test_inference_is_metadata_only(self):
        meta = {"gen_ai.operation.name": "chat", "gen_ai.provider.name": "openai",
                "gen_ai.usage.input_tokens": 15, "gen_ai.usage.output_tokens": 0}
        valid = vet("#AdminInferenceMetadata", meta)
        self.assertEqual(valid.returncode, 0, valid.stderr)
        for bad in [{"gen_ai.input.messages": []}, {"gen_ai.output.messages": []},
                    {"gen_ai.system_instructions": "secret"}, {"gen_ai.provider.name": "secret"},
                    {"gen_ai.usage.input_tokens": -1}, {"gen_ai.conversation.id": "secret"}]:
            with self.subTest(bad=bad):
                self.assertNotEqual(vet("#AdminInferenceMetadata", meta | bad).returncode, 0)

    def test_deterministic_registry_and_wrong_archive(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            export_registry(root / "a")
            export_registry(root / "b")
            for name in ("manifest.yaml", "admin.yaml"):
                self.assertEqual((root / "a" / name).read_bytes(), (root / "b" / name).read_bytes())
            with self.assertRaises(FileExistsError):
                export_registry(root / "a")
            with self.assertRaisesRegex(ValueError, "digest"):
                check_registry(root / "a" / "admin.yaml")


if __name__ == "__main__":
    unittest.main()
