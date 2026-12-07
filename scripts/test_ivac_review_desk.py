"""Invented cases only. Run with the IVAC integration environment."""

import json
import runpy
import subprocess
import tempfile
import unittest
from copy import deepcopy
from dataclasses import replace
from decimal import Decimal
from pathlib import Path

import ivac_desk_directory
import ivac_review_desk as desk
from generate_ivac_regulatory_types import generate
from ivac_desk_example import example, fixture_scope


class DeskTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.input, cls.bindings = example()
        cls.original = desk.project(
            cls.input, scope=fixture_scope(cls.input), bindings=cls.bindings
        )

    def setUp(self):
        self.value = deepcopy(self.input)
        self.w = self.value["workbench"]
        self.q = self.w["qualifications"]["example"]
        self.comp = self.q["compendium"]
        self.unit = self.comp["units"]["unitA"]
        self.links = [
            dict(
                l,
                evidenceID=self.w["anchors"][l["anchorID"]]["evidence"]["id"],
                transcription="image-checked",
            )
            for l in self.value["links"]
        ]

    def evaluate(self, *extra):
        qs = {
            (q["unitID"], q["classID"], q["alternativeID"]): q for q in (self.q, *extra)
        }
        return desk._evaluate(self.unit, qs, self.links, desk._policy())

    def test_projection(self):
        pack = self.original
        first, second = pack["desk"]["units"]
        self.assertEqual(first["evaluation"]["candidateClasses"], ["classA"])
        self.assertEqual(
            first["evaluation"]["paths"][0]["criteria"][1]["contrary"], ["counter"]
        )
        self.assertEqual(
            first["evaluation"]["paths"][1]["criteria"][0]["supporting"], ["grip"]
        )
        self.assertNotIn("evaluation", second)
        self.assertEqual(pack["desk"]["calculation"]["state"], "unresolved")
        self.assertEqual(pack["sections"]["Support"][0]["links"], ["meal"])
        self.assertEqual(pack["sections"]["Activity"][0]["links"], ["grip"])
        self.assertEqual(
            pack["sections"]["Assessment"][0]["fields"][3][1], "clinical-evaluation"
        )
        self.assertEqual(
            pack["sections"]["Assessment"][1]["fields"][3][1], "internal-opinion"
        )
        self.assertEqual(
            pack,
            desk.project(
                self.value, scope=fixture_scope(self.value), bindings=self.bindings
            ),
        )

    def test_multiple_classes_and_no_pooling(self):
        other = deepcopy(self.q)
        other["classID"] = "second"
        self.unit["classes"]["second"] = dict(
            self.unit["classes"]["classA"], id="second"
        )
        self.assertEqual(self.evaluate(other)["candidateClasses"], ["classA"])
        self.links.append(
            dict(
                self.links[2],
                id="other",
                target=dict(self.links[2]["target"], classID="second"),
            )
        )
        self.assertEqual(self.evaluate(other)["candidateClasses"], ["classA", "second"])
        self.links[2]["target"].update(alternativeID="pathA", criterionID="alpha")
        self.assertEqual(self.evaluate(other)["candidateClasses"], ["second"])

    def test_conflict_retains_both_and_abstains(self):
        self.links[5]["target"] = self.links[2]["target"]
        evaluation = self.evaluate()
        result = evaluation["paths"][1]["criteria"][0]
        self.assertEqual(
            (result["supporting"], result["contrary"]), (["grip"], ["counter"])
        )
        self.assertTrue(evaluation["abstentionReason"])
        self.assertFalse(evaluation["candidateClasses"])

    def test_unknowns_and_unresolved_applicability(self):
        self.links[2]["transcription"] = "machine-unreviewed"
        self.assertFalse(self.evaluate()["candidateClasses"])
        self.links[2]["transcription"] = "image-checked"
        self.q["applicability"]["state"] = "unresolved"
        self.assertFalse(self.evaluate()["candidateClasses"])
        self.q["applicability"]["state"] = "selected"
        for disposition in ("contradicted", "insufficient-evidence", "not-applicable"):
            self.q["assessments"]["gamma"]["disposition"] = disposition
            self.assertFalse(self.evaluate()["candidateClasses"])

    def test_scope_and_bad_links(self):
        scope = fixture_scope(self.value)
        for altered in [
            replace(scope, case_id="other"),
            replace(scope, snapshot_id="later"),
            replace(scope, source_version="other"),
            replace(scope, links=frozenset()),
        ]:
            with self.assertRaises(PermissionError):
                desk.project(self.value, scope=altered, bindings=self.bindings)
        for update in [
            {"anchorID": "internal"},
            {"parentID": "help"},
            {"unitID": "missing"},
            {"topic": "research"},
            {"target": dict(self.links[2]["target"], criterionID="bad")},
        ]:
            v = deepcopy(self.value)
            v["links"][2].update(update)
            with self.assertRaises(subprocess.CalledProcessError):
                desk.wb.cue_validate(v, "#DeskReview")
        self.value["links"][0]["id"] = "edited"
        with self.assertRaises(PermissionError):
            desk.project(self.value, scope=scope, bindings=self.bindings)

    def test_supplement_does_not_replace_initial(self):
        initial = deepcopy(self.original)
        self.w["snapshots"]["later"] = {
            "id": "later",
            "caseID": "synthetic-case",
            "stage": "supplement",
            "ordinal": 1,
            "previousSnapshotID": "initial",
            "recordedAt": "2026-02-01T00:00:00Z",
        }
        self.value["snapshotID"] = "later"
        # Historical records do not become links in the supplement.
        with self.assertRaises(subprocess.CalledProcessError):
            desk.wb.cue_validate(self.value, "#DeskReview")
        self.value["links"] = []
        self.w["qualifications"] = {}
        new = desk.project(
            self.value,
            scope=replace(fixture_scope(self.value), snapshot_id="later"),
            bindings=self.bindings,
        )
        self.assertEqual(new["desk"]["snapshot"]["previousSnapshotID"], "initial")
        self.assertFalse(new["desk"]["units"][0]["evaluation"]["candidateClasses"])
        self.assertEqual(initial, self.original)

    def test_no_implicit_money(self):
        selected = {
            "unitID": "unitA",
            "classID": "classA",
            "baseline": Decimal("2.5"),
            "overlap": "clear",
        }
        request = {
            "version": "fixture-only/v1",
            "sourceVersion": "synthetic-2021",
            "asOf": "2026-01-01",
            "selections": [selected],
            "monetaryBase": Decimal("1000.05"),
        }

        def run(usage="synthetic-test"):
            return desk._calculation(
                self.comp, "2026-01-01", request, usage, self.links
            )

        self.assertEqual(run()["amount"], Decimal("100.01"))
        self.assertNotIn("amount", run("private-assessment"))
        for bad in [
            {"overlap": "unresolved"},
            {"overlap": "excluded"},
            {"baseline": 20},
        ]:
            request["selections"] = [dict(selected, **bad)]
            self.assertNotIn("amount", run())
        request["selections"] = [selected, selected]
        self.assertNotIn("amount", run())
        request["selections"] = [selected]
        del selected["baseline"]
        self.assertNotIn("amount", run())
        selected["baseline"] = 0
        self.unit["classes"]["classA"]["percentage"] = {
            "kind": "range",
            "minimum": 5,
            "maximum": 10,
        }
        self.assertNotIn("amount", run())
        selected["selectedRate"] = 7
        del request["monetaryBase"]
        self.assertEqual(run()["percentage"], 7)
        self.assertNotIn("amount", run())

    def test_generated_transport(self):
        schema, code = generate("deskTransport", desk.wb.PACKAGE)
        self.assertIn("edge", json.loads(schema)["properties"])
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "edge.py"
            path.write_bytes(code)
            types = runpy.run_path(str(path))
            model = types["DeskEdgeRow"]
            model.model_rebuild(_types_namespace=types)
            row = {
                "workbenchID": "w",
                "snapshotID": "s",
                "sourceVersion": "v",
                "linkID": "l",
                "anchorID": "a",
                "position": 0,
            }
            self.assertEqual(model.model_validate(row).model_dump(mode="json"), row)
            with self.assertRaises(ValueError):
                model.model_validate(dict(row, adjudication="granted"))

    def test_reference_directory(self):
        pack = ivac_desk_directory.directory()
        units = pack["desk"]["units"]
        self.assertEqual(
            [sum(u["schedule"] == k for u in units) for k in ("I", "II")], [48, 12]
        )
        self.assertTrue(
            all(u["referenceOnly"] and "evaluation" not in u for u in units)
        )
        self.assertTrue(all(u["label"] in u["citation"]["exactText"] for u in units))


if __name__ == "__main__":
    unittest.main(verbosity=2)
