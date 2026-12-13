"""Exercise the telemetry contract with public synthetic data; no SDK or host is started."""

import copy
import json
import subprocess
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[3]
PACKAGE = "./contracts/state/reconciliation-telemetry"


def export(expression):
    output = subprocess.check_output(
        ["cue", "export", PACKAGE, "-e", expression], cwd=ROOT, text=True
    )
    return json.loads(output)


def validate(definition, data):
    return subprocess.run(
        ["cue", "vet", "-c", PACKAGE, "-d", definition, "json:", "-"],
        input=json.dumps(data), cwd=ROOT, capture_output=True, text=True,
    )


class TelemetryContractTests(unittest.TestCase):
    def test_projection(self):
        project = export("pythonProject.output")
        self.assertEqual(
            project["project"]["dependencies"],
            ["opentelemetry-api==1.46.1", "opentelemetry-sdk==1.46.1"],
        )
        self.assertFalse(project["tool"]["uv"]["package"])
        manifest = export("manifest")
        self.assertEqual(manifest["file_format"], "definition_manifest/2.0")
        self.assertEqual(
            manifest["dependencies"],
            [{"schema_url": "https://opentelemetry.io/schemas/1.45.0",
              "registry_path": "../upstream/model"}],
        )
        run, comparisons = export("model.groups")
        self.assertEqual(run["span_name"]["templates"], ["factory.reconciliation.run"])
        self.assertEqual(comparisons["instrument"], "counter")
        dimensions = {
            attr["id"]: {member["value"] for member in attr["type"]["members"]}
            for attr in comparisons["attributes"]
        }
        self.assertEqual(set(dimensions), {
            "factory.reconciliation.capability", "factory.reconciliation.disposition"
        })
        self.assertEqual(dimensions["factory.reconciliation.disposition"], {
            "agreement", "confirmed-drift", "missing-evidence", "inapplicable"
        })
        self.assertIn("desktop-worktrees", dimensions["factory.reconciliation.capability"])

    def test_metric_labels_have_a_closed_value_and_key_set(self):
        labels = {
            "factory.reconciliation.capability": "worker-supervision",
            "factory.reconciliation.disposition": "confirmed-drift",
        }
        valid = validate("#MetricAttributes", labels)
        self.assertEqual(valid.returncode, 0, valid.stderr)
        for replacement in [
            {"factory.reconciliation.capability": "/private/machine/checkout"},
            {"session.id": "native-identifier"},
            {"factory.reconciliation.disposition": "admitted"},
        ]:
            with self.subTest(replacement=replacement):
                self.assertNotEqual(validate("#MetricAttributes", labels | replacement).returncode, 0)

    def test_passing_requires_complete_nonempty_evidence(self):
        counts = {
            "canonicalProjectIdentityCollisions": 0,
            "duplicateBindings": 0,
            "undeclaredDependencyAcquisitions": 0,
            "falsePositiveAdmissions": 0,
            "crossWorktreeInterference": 0,
            "privateIdentifierLeaksInMetricLabels": 0,
        }
        coverage = {"required": 2, "verified": 2}
        passing = {
            "completeFixtureAccounting": True, "inventoryPasses": 2,
            "negativeAdmissionCases": 1, "distinctWorktreesExercised": 2,
            "counts": counts, "seededDrift": coverage,
            "instructions": {scope: coverage for scope in ["conversation", "execution", "review"]},
        }
        valid = validate("#PassingQualification", passing)
        self.assertEqual(valid.returncode, 0, valid.stderr)
        failures = [
            ("completeFixtureAccounting", False),
            ("counts", counts | {"undeclaredDependencyAcquisitions": 1}),
            ("counts", {"duplicateBindings": 0}),
            ("negativeAdmissionCases", 0),
            ("distinctWorktreesExercised", 1),
            ("inventoryPasses", 1),
            ("seededDrift", {"required": 0, "verified": 0}),
            ("seededDrift", {"required": 2, "verified": 1}),
        ]
        for scope in passing["instructions"]:
            incomplete = copy.copy(passing["instructions"])
            del incomplete[scope]
            failures.append(("instructions", incomplete))
        for key, value in failures:
            with self.subTest(key=key, value=value):
                self.assertNotEqual(
                    validate("#PassingQualification", passing | {key: value}).returncode, 0
                )


if __name__ == "__main__":
    unittest.main()
