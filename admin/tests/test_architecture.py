"""Check the declared architecture against the files and the public wire format."""

import json
import os
from pathlib import Path
import re
import subprocess
import sys
from typing import get_args
import unittest

ROOT = Path(__file__).resolve().parents[2]
ADMIN = ROOT / "admin"
sys.path.insert(0, str(ADMIN / "scripts"))
import contract_io
import generated
import observe
import reconcile


class ArchitectureTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.plan = contract_io.load_contract()
        cls.arch = cls.plan["governance"]["architecture"]
        cls.projection = cls.arch["projection"]

    def test_inventory_and_entrypoint(self):
        main = ROOT / self.arch["entrypoint"]
        modules = ROOT / self.arch["moduleDirectory"]
        self.assertEqual(main, ADMIN / "contracts/main.cue")
        self.assertEqual(modules, main.parent / "modules")
        sources = set()
        for folder, dirs, files in os.walk(ADMIN):
            dirs[:] = [name for name in dirs if name not in {".venv", ".agents"}]
            sources.update((Path(folder) / name).relative_to(ROOT).as_posix()
                           for name in files if name.endswith(".cue"))
        self.assertEqual(sources,
                         {self.arch["entrypoint"], *self.arch["ownership"]["profiles"],
                          *(f"{self.arch['moduleDirectory']}/{f}" for f in self.arch["modules"])})
        # In a cue fmt formatted fragment, public field declarations start in
        # column zero. Ignore comments, imports and package-private helpers.
        declared = set()
        for filename, names in self.arch["modules"].items():
            source = (modules / filename).read_text()
            self.assertRegex(source, r"(?m)^package modules$")
            self.assertCountEqual(re.findall(r"^(#?[A-Za-z]\w*):", source, re.M), names)
            self.assertTrue(declared.isdisjoint(names), filename)
            declared.update(names)
        forwarding = re.findall(r"^(#?\w+):\s+modules\.(#?\w+)$", main.read_text(), re.M)
        self.assertCountEqual(forwarding, [(name, name) for name in declared])
        tracker = json.loads(subprocess.check_output(
            ["cue", "export", contract_io.CONTRACTS, "-e", "tracker.issue.authority"], cwd=ROOT))
        self.assertEqual(tracker, [{"path": self.arch["entrypoint"], "role": "semantic"}])

    def test_declared_adapters_and_owners(self):
        p, a = self.projection, self.arch
        wire = p["serialization"]
        self.assertEqual(wire["package"], contract_io.CONTRACTS)
        self.assertEqual(wire["expression"], contract_io.EXPRESSION)
        self.assertEqual(ROOT / wire["adapter"], Path(contract_io.__file__))
        paths = {p["generator"], p["generated"], wire["adapter"],
                 *(item["path"] for item in p["adapters"].values())}
        self.assertEqual(paths, {x.relative_to(ROOT).as_posix() for x in (ADMIN / "scripts").glob("*.py")})
        for name in paths:
            self.assertNotIn("contracts/modules", (ROOT / name).read_text())
        for rel in [a["ownership"]["manifestProjector"], a["validation"]["script"],
                    a["validation"]["workflow"], *a["ownership"]["profiles"]]:
            self.assertTrue((ROOT / rel).is_file(), rel)
        self.assertEqual(a["validation"]["permissions"], self.plan["ci"]["permissions"])
        self.assertEqual(a["reconciliation"]["proof"], self.plan["evidence"])
        self.assertTrue((ROOT / a["validation"]["tests"]).is_dir())

    def test_projection_matches_the_contract_and_generated_types(self):
        vocabulary = self.projection["vocabulary"]
        self.assertEqual(vocabulary, {
            "Capability": self.plan["capabilities"],
            "Disposition": sorted(self.plan["maintenance"]["on"]),
            "Status": sorted(self.plan["ci"]["statuses"]),
        })
        for symbol, members in vocabulary.items():
            self.assertEqual(get_args(getattr(generated, symbol)), tuple(members))

    def test_wire_roundtrip_and_rejections(self):
        wire = self.projection["serialization"]
        reconcile.vet(wire["schema"], self.plan)
        reordered = contract_io.encode(self.plan)
        self.assertEqual(contract_io.verify_serialized(reordered), self.plan)
        for change in ({k: v for k, v in self.plan.items() if k != "governance"},
                       self.plan | {"ci": {"statuses": {"agreement": False}}},
                       self.plan | {"unexpected": True}):
            with self.assertRaisesRegex(ValueError, "serialized plan"):
                contract_io.verify_serialized(contract_io.encode(change))
        with self.assertRaisesRegex(ValueError, "duplicate JSON key"):
            contract_io.verify_serialized(b'{"ci": {}, "ci": {}}')
        with self.assertRaisesRegex(ValueError, "unsupported contract field"):
            contract_io.export("modules")

    def test_governance_rejects_layout_and_projection_drift(self):
        for change, diagnostic in [
            ({"entrypoint": "alternate.cue"}, "entrypoint"),
            ({"modules": {"extra.cue": ["#Extra"]}}, "field not allowed"),
            ({"projection": {"serialization": {"package": "./admin/contracts/modules"}}},
             "serialization.package"),
            ({"projection": {"vocabulary": {"Status": ["invented"]}}}, "vocabulary.Status"),
            ({"validation": {"permissions": {"contents": "write"}}}, "permissions.contents"),
            ({"reconciliation": {"proof": {"externalCheckpoint": False}}}, "externalCheckpoint"),
        ]:
            with self.subTest(diagnostic=diagnostic), self.assertRaisesRegex(ValueError, diagnostic):
                reconcile.vet("#Governance", {"architecture": change})

    def test_observer_cannot_supply_a_witness(self):
        measurement = observe.observe(ROOT, self.plan["inventory"]["projects"][0])
        reconcile.vet("#Measurement", measurement)
        with self.assertRaisesRegex(ValueError, "witness"):
            reconcile.vet("#Measurement", measurement | {"witness": "sha256:" + "0" * 64})
        with self.assertRaisesRegex(ValueError, "witness"):
            reconcile.vet("#Observation", measurement)


if __name__ == "__main__":
    unittest.main()
