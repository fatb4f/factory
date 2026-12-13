"""Compare independently supplied capability observations against a pinned revision."""

import json
import subprocess
from pathlib import Path

import pytest


ROOT = Path(__file__).resolve().parents[2]


def export(expression):
    return json.loads(subprocess.check_output(
        ["cue", "export", "./compute", "-e", expression], cwd=ROOT, text=True,
    ))


def vet(record, package="./contracts/state", schema="#CapabilityComparison"):
    return subprocess.run(
        ["cue", "vet", "-c", package, "-d", schema, "json:", "-"],
        input=json.dumps(record), cwd=ROOT, capture_output=True, text=True,
    )


@pytest.fixture
def comparison():
    return {
        "capability": "example",
        "scope": "observed-behavior",
        "owner": "compute",
        "baselineRevision": "fixture-v1",
        "desired": {"supervisor": "systemd", "workers": ["observer"]},
        "disposition": "agreement",
        "evidence": ["fixture:observed-supervisor"],
    }


@pytest.mark.parametrize("observed,disposition,valid", [
    ({"workers": ["observer"], "supervisor": "systemd"}, "agreement", True),
    ({"workers": ["observer"], "supervisor": "systemd"}, "confirmed-drift", False),
    ({"workers": ["observer"], "supervisor": "s6"}, "confirmed-drift", True),
    ({"supervisor": "systemd"}, "agreement", False),
    ({"supervisor": "systemd"}, "missing-evidence", False),
    ({"supervisor": "systemd"}, "inapplicable", False),
])
def test_independent_observation(comparison, observed, disposition, valid):
    comparison.update(observed=observed, disposition=disposition)
    if disposition in {"inapplicable", "missing-evidence"}:
        comparison["reason"] = "synthetic scope"
    if disposition == "inapplicable":
        comparison["applicabilityRule"] = comparison["evidence"][0]
    result = vet(comparison)
    assert (result.returncode == 0) == valid, result.stderr


@pytest.mark.parametrize("disposition", ["agreement", "confirmed-drift"])
def test_comparable_cases_require_supplied_observation_and_evidence(comparison, disposition):
    comparison["disposition"] = disposition
    assert vet(comparison).returncode != 0
    comparison["observed"] = comparison["desired"] if disposition == "agreement" else 0
    comparison["evidence"] = []
    assert vet(comparison).returncode != 0


@pytest.mark.parametrize("disposition", ["missing-evidence", "inapplicable"])
def test_unknown_or_inapplicable_requires_a_reason(comparison, disposition):
    comparison.update(disposition=disposition, evidence=[])
    if disposition == "inapplicable":
        comparison.update(applicabilityRule="fixture:policy", evidence=["fixture:policy"])
    assert vet(comparison).returncode != 0
    comparison["reason"] = "No applicable fixture probe."
    result = vet(comparison)
    assert result.returncode == 0, result.stderr


@pytest.mark.parametrize("scope", [None, "planned-effect"])
def test_scope_must_identify_policy_or_behavior(comparison, scope):
    comparison["observed"] = comparison["desired"]
    if scope is None:
        del comparison["scope"]
    else:
        comparison["scope"] = scope
    result = vet(comparison)
    assert result.returncode != 0 and "scope" in result.stderr


@pytest.mark.parametrize("rule,evidence", [(None, ["fixture:policy"]), ("fixture:policy", []),
                                            ("fixture:policy", ["fixture:observation"])])
def test_exclusion_requires_the_rule_in_its_evidence(comparison, rule, evidence):
    comparison.update(disposition="inapplicable", reason="Endpoint-only host", evidence=evidence)
    if rule is not None:
        comparison["applicabilityRule"] = rule
    assert vet(comparison).returncode != 0


def test_matrix_separates_pinned_policy_drift_from_observation_gaps():
    matrix = export("reconciliation")
    rows = matrix["rows"]
    expected = {
        "confirmed-drift": {"worker-supervision", "python-execution"},
        "agreement": {"service-management", "python-packaging", "xonsh",
                      "runtime-activation", "domain-execution"},
        "missing-evidence": {"codex-app-server", "desktop-worktrees", "android-access"},
    }
    assert set(rows) == set.union(*expected.values())
    for disposition, keys in expected.items():
        assert {key for key, row in rows.items() if row["disposition"] == disposition} == keys
    for key, row in rows.items():
        assert row["capability"] == key
        assert row["scope"] == (
            "observed-behavior" if key in expected["missing-evidence"] else "integrated-policy"
        )
        assert row["baselineRevision"] == matrix["baselineRevision"]
        for evidence in row["evidence"]:
            path, _ = evidence.split("#")
            subprocess.run(["git", "cat-file", "-e", f'{row["baselineRevision"]}:{path}'],
                           cwd=ROOT, check=True)
    candidate = export("harnessReview.architecture.capabilities")
    assert candidate["s6"]["decision"] == "reject"
    assert candidate["uv"]["decision"] == "adopt"
    assert candidate["uvRun"]["decision"] == "conditional"
    assert export("admission.disposition") == "proposed"
    assert export("domain.domainWork") == "not-admitted"


def test_domain_rejects_observation_from_another_capability():
    row = export('reconciliation.rows["worker-supervision"]')
    row["observed"] = "uv-offline-release"
    result = vet(row, "./compute", "#ComputeComparison")
    assert result.returncode != 0 and "observed" in result.stderr
