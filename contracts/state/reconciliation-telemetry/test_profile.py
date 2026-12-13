"""Exercise the telemetry contract with public synthetic data; no SDK or host is started."""

import hashlib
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


def coverage_fixture(target):
    method = "offline-reconciler-output" if target == "seeded-drift" else "offline-instruction-probe"
    cases = [target + "-one", target + "-two"]

    def artifact(source, case_ids):
        raw = json.dumps({"source": source, "target": target, "cases": case_ids}).encode()
        return {"digest": "sha256:" + hashlib.sha256(raw).hexdigest(), "cases": case_ids}

    return {
        "required": 2, "verified": 2,
        "evidence": {
            "target": target, "method": method,
            "fixture": artifact("fixture-manifest", cases),
            "result": artifact(method, list(reversed(cases))),
        },
    }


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
            {"evidence.digest": "sha256:" + "1" * 64},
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
        coverage = coverage_fixture("seeded-drift")
        passing = {
            "completeFixtureAccounting": True, "inventoryPasses": 2,
            "negativeAdmissionCases": 1, "distinctWorktreesExercised": 2,
            "counts": counts, "seededDrift": coverage,
            "instructions": {scope: coverage_fixture(scope) for scope in ["conversation", "execution", "review"]},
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
            ("seededDrift", {"required": 2, "verified": 2}),
            ("seededDrift", coverage | {"required": 0, "verified": 0}),
            ("seededDrift", coverage | {"verified": 1}),
            ("seededDrift", coverage | {"required": 3, "verified": 3}),
            ("seededDrift", coverage_fixture("review")),
        ]
        for scope in passing["instructions"]:
            incomplete = dict(passing["instructions"])
            del incomplete[scope]
            failures.append(("instructions", incomplete))
            failures.append(("instructions", passing["instructions"] | {
                scope: {"required": 2, "verified": 2},
            }))
        evidence = coverage["evidence"]
        result = evidence["result"]
        empty_evidence = evidence | {
            "fixture": evidence["fixture"] | {"cases": []},
            "result": result | {"cases": []},
        }
        failures.append(("seededDrift", {"required": 0, "verified": 0, "evidence": empty_evidence}))
        failures.append(("instructions", passing["instructions"] | {
            "execution": passing["instructions"]["conversation"],
        }))
        for replacement in [
            {"method": "otel-metric"},
            {"fixture": {"cases": evidence["fixture"]["cases"]}},
            {"result": result | {"digest": "/private/local/file"}},
            {"result": result | {"digest": evidence["fixture"]["digest"]}},
            {"result": result | {"cases": ["unrelated-case", "seeded-drift-two"]}},
            {"result": result | {"cases": ["seeded-drift-two", "seeded-drift-two"]}},
        ]:
            failures.append(("seededDrift", coverage | {"evidence": evidence | replacement}))
        for key, value in failures:
            with self.subTest(key=key, value=value):
                self.assertNotEqual(
                    validate("#PassingQualification", passing | {key: value}).returncode, 0
                )


if __name__ == "__main__":
    unittest.main()
