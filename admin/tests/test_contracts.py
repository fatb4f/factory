"""Synthetic CUE controls. Every rejection must identify the expected constraint."""

from copy import deepcopy
import json
from pathlib import Path
import subprocess
import unittest

ROOT = Path(__file__).resolve().parents[2]
CONTRACTS = "./admin/contracts"


def token(n):
    return f"sha256:{n:064x}"


class ContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.plan = json.loads(subprocess.check_output(
            ["cue", "export", CONTRACTS, "-e", "contract"], cwd=ROOT))
        cls.projects = cls.plan["inventory"]["projects"]

    def vet(self, schema, data, diagnostic=None):
        proc = subprocess.run(["cue", "vet", "-c", CONTRACTS, "-d", schema, "json:", "-"],
                              cwd=ROOT, input=json.dumps(data), capture_output=True, text=True)
        if diagnostic is None:
            self.assertEqual(proc.returncode, 0, proc.stderr)
        else:
            self.assertNotEqual(proc.returncode, 0, diagnostic)
            self.assertIn(diagnostic, proc.stderr)

    def sample(self, at=5_000_000):
        # Deliberately use synthetic mismatches, independent of all desired digests.
        observations = [
            dict(id=p["id"], root=p["root"], manifest=token(11), lock=token(12),
                 freshness="stale", observedAt=at - 1, witness=token(at + i))
            for i, p in enumerate(self.projects)
        ]
        return dict(revision="a" * 40, policyDigest=token(42), evaluatedAt=at,
                    tooling=self.plan["ci"]["tools"] | {"python": "3.12.0"},
                    observations=observations)

    def test_fixed_permissions(self):
        self.vet("#Governance", self.plan["governance"])
        self.vet("#Governance", {"operations": {"mutate": {}}}, "operations.mutate: field not allowed")
        self.vet("#Governance", {"effects": {"apply": True}}, "effects.apply: conflicting values")
        for field, value in [("writes", ["manifest"]), ("requiresGates", ["offline"])]:
            with self.subTest(field=field):
                self.vet("#Governance", {"operations": {"observe": {field: value}}},
                         f"operations.observe.{field}: incompatible list lengths")

    def test_inventory_identity(self):
        self.vet("#Inventory", self.plan["inventory"])
        a, b = self.projects
        for key, error in [("root", "_uniqueRoots"), ("id", "_uniqueIDs")]:
            self.vet("#Inventory", {"projects": [a, b | {key: a[key]}]}, error)

    def test_bound_and_fresh(self):
        sample = self.sample()
        self.vet("#Sample", sample)
        a, b = sample["observations"]
        self.vet("#Sample", sample | {"observations": [a]}, "_allProjects")
        cutoff = sample["evaluatedAt"] - self.plan["maintenance"]["maxAgeSeconds"] * 1000
        for change, error in [({"root": a["root"]}, "sameRoot"),
                              ({"id": a["id"]}, "sameID"),
                              ({"witness": a["witness"]}, "_distinct"),
                              ({"observedAt": cutoff}, "timely"),
                              ({"observedAt": sample["evaluatedAt"] + 1}, "timely")]:
            with self.subTest(change=change):
                self.vet("#Sample", sample | {"observations": [a, b | change]}, error)

    def test_derived_verdict(self):
        sample = self.sample()
        for expected in ("drift", "incomplete"):
            if expected == "incomplete":
                sample["observations"][0].update(lock=None, freshness=None)
            self.vet("#Assessment", {"input": sample, "status": expected})
            self.vet("#Assessment", {"input": sample, "status": "agreement"},
                     "status: conflicting values")

    def test_history_lineage(self):
        # CUE checks structure. The adapter independently recomputes the hashes.
        a = dict(sequence=1, parent=None, sample=self.sample(), digest=token(1))
        b = dict(sequence=2, parent=a["digest"], sample=self.sample(5_000_010), digest=token(2))
        self.vet("#History", {"entries": [a, b]})
        for change, error in [({"parent": token(0)}, "linked"),
                              ({"sequence": 3}, "ordinal"),
                              ({"sample": self.sample()}, "increasing"),
                              ({"sample": self.sample(5_000_001)}, "newer"),
                              ({"sample": b["sample"] | {"revision": "b" * 40}}, "sameRevision"),
                              ({"sample": b["sample"] | {"policyDigest": token(0)}}, "samePolicy")]:
            with self.subTest(error=error):
                self.vet("#History", {"entries": [a, b | change]}, error)

    def test_only_append_one(self):
        entries = [dict(sequence=i, parent=token(i - 1) if i > 1 else None,
                        sample=self.sample(i * 10), digest=token(i)) for i in (1, 2, 3)]
        before = {"entries": entries[:2]}

        def transition(after, error=None):
            self.vet("#Transition", {"before": before, "after": {"entries": after}}, error)

        transition(entries)
        transition(entries[:1], "_appendOne")
        transition(entries[:2], "_appendOne")
        rewrite = deepcopy(entries)
        rewrite[0]["sample"]["observations"][0]["manifest"] = token(50)
        rewrite[0]["digest"] = rewrite[1]["parent"] = token(51)
        rewrite[1]["digest"] = rewrite[2]["parent"] = token(52)
        rewrite[2]["digest"] = token(53)
        self.vet("#History", {"entries": rewrite})
        transition(rewrite, "_preserved")

    def test_conservation(self):
        a = dict(subject=token(1), content=token(3), category="alpha", status="archived")
        b = dict(subject=token(2), content=token(4), category="beta", status="kept")
        valid = dict(categories=["alpha", "beta"], source=[a, b], filed=[b, a])
        self.vet("#Filing", valid)
        self.vet("#Filing", valid | {"filed": [a]}, "_sameSize")
        self.vet("#Filing", valid | {"source": [a, a], "filed": [a, a]}, "_unique")
        self.vet("#Filing", valid | {"categories": ["beta"]}, "declared")
        for altered in [a, b | {"category": "alpha"}, b | {"status": "archived"},
                        b | {"content": token(5)}]:
            with self.subTest(altered=altered):
                self.vet("#Filing", valid | {"filed": [altered, a]}, "preserved")


if __name__ == "__main__":
    unittest.main()
