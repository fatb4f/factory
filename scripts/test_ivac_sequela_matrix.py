"""Invented records exercise report ordering, source roles and authorization."""
import copy
import subprocess
import unittest

import ivac_workbench as workbench
from ivac_sequela_matrix import project
from personal.ivac.workbench.generated.sequela_matrix import MatrixTransport


def link(role, text, refs, stance="documented"):
    return dict(role=role, text=text, refs=refs, stance=stance)


class ReviewMatrixTests(unittest.TestCase):
    def setUp(self):
        first = dict(id="item-z", origin="report-item", label="First function", anchor="p. 1, line 4",
                     links=[link("report-item", "Original report item", ["treating"]),
                            link("internal-opinion", "Sample internal view", ["opinion"]),
                            link("formal-decision", "Sample decision", ["decision"]),
                            link("daily-function", "Retained task", ["daily"], "contrary"),
                            link("research", "Group finding", ["paper"], "population-context")])
        second = dict(id="item-a", origin="report-item", label="Second function", anchor="p. 3, line 2",
                      links=[link("report-item", "Another report item", ["treating"])])
        proposal = dict(id="proposal", origin="additional-hypothesis", label="Proposed review",
                        anchor="Absent from the source assessment",
                        links=[link("review-question", "Which observations persist?", [], "unresolved")])
        self.matrix = dict(caseID="invented-case", snapshotID="version-a", rows=[proposal, first, second])
        self.scope = dict(case_id="invented-case", snapshot_id="version-a",
                          authorized_records={"item-z": frozenset(), "item-a": frozenset(), "proposal": frozenset(),
                                              "treating": {"report-item"}, "opinion": {"internal-opinion"},
                                              "decision": {"formal-decision"}, "daily": {"daily-function"},
                                              "paper": {"research"}})

    def test_round_trip_and_ordered_projection(self):
        model = MatrixTransport.model_validate(self.matrix)
        self.assertEqual(MatrixTransport.model_validate_json(model.model_dump_json(exclude_unset=True)).model_dump(mode="json", exclude_unset=True),
                         self.matrix)
        rows = project(self.matrix, **self.scope)
        self.assertEqual([row["id"] for row in rows], ["item-z", "item-a", "proposal"])
        self.assertEqual([row["matrix"]["origin"] for row in rows], ["report", "report", "proposed"])
        self.assertTrue(all(row["collection"] == "Sequela matrix" for row in rows))
        first = rows[0]["matrix"]["columns"]
        self.assertEqual([entry["refs"] for entry in first["ivac"]], [["opinion"], ["decision"]])
        self.assertIn("contrary", first["daily"][0]["text"].lower())
        self.assertIn("population", first["research"][0]["text"].lower())
        self.assertEqual(rows[-1]["matrix"]["columns"]["review"][0]["refs"], [])
        self.assertEqual(project({**self.matrix, "rows": []}, **self.scope), [])

    def test_context_sources_keep_their_roles_and_positions(self):
        links = self.matrix["rows"][1]["links"]
        decision = links[2]
        decision.update(refs=["opinion", "decision", "paper"],
                        contextualRoles={"opinion": "internal-opinion", "paper": "research"})
        links.append({**link("daily-function", "Source gap", ["archive"], "unresolved"),
                      "contextualRoles": {"archive": "source-record"}})
        self.scope["authorized_records"]["archive"] = {"source-record"}
        result = project(self.matrix, **self.scope)[0]["matrix"]["columns"]
        self.assertEqual(result["ivac"][1]["refs"], decision["refs"])
        self.assertEqual(result["daily"][-1]["refs"], ["archive"])
        decision["contextualRoles"]["opinion"] = "clinical-assessment"
        with self.assertRaises(PermissionError):
            project(self.matrix, **self.scope)

    def test_reject_missing_scope_or_mislabelled_reference(self):
        for overrides in [{"case_id": "other-case"}, {"snapshot_id": "other-snapshot"},
                          {"authorized_records": {**self.scope["authorized_records"], "opinion": {"formal-decision"}}},
                          {"authorized_records": {k: v for k, v in self.scope["authorized_records"].items()
                                                  if k not in {"item-a"}}}]:
            with self.subTest(scope=overrides), self.assertRaises(PermissionError):
                project(self.matrix, **{**self.scope, **overrides})

    def test_cue_rejects_invalid_sources_and_roles(self):
        mutations = [
            lambda rows: rows.append(copy.deepcopy(rows[1])),
            lambda rows: rows[0]["links"].extend(rows[1]["links"]),
            lambda rows: rows[1]["links"].clear(),
            lambda rows: rows[1]["links"][0].update(refs=[]),
            lambda rows: rows[1]["links"][1].update(refs=["opinion", "opinion"]),
            lambda rows: rows[1]["links"][-1].update(stance="documented"),
            lambda rows: rows[1]["links"][1].update(stance="population-context"),
            lambda rows: rows[1]["links"][2].update(contextualRoles={"absent": "internal-opinion"}),
            lambda rows: rows[1]["links"][2].update(contextualRoles={"decision": "formal-decision"}),
            lambda rows: rows[1]["links"][2].update(contextualRoles={"decision": "internal-opinion"}),
        ]
        for index, mutate in enumerate(mutations):
            matrix = copy.deepcopy(self.matrix)
            mutate(matrix["rows"])
            with self.subTest(index=index), self.assertRaises(subprocess.CalledProcessError):
                workbench.cue_validate(matrix, "#ReportReviewMatrix")


    def _add_reintegration(self):
        row = self.matrix["rows"][0]
        row["reintegration"] = {
            "kind": "sustainable-reintegration",
            "status": "clinical-hypothesis",
            "hypothesis": "Does intermittent capacity differ from sustained participation?",
            "causation": "unresolved",
            "permanence": "unresolved",
            "legalApplicability": "not-determined",
            "gaps": {"education": "Attendance missing", "occupation": "Duration unknown",
                     "social": "Support unknown"},
        }
        row["links"].extend([
            {**link("daily-function", "Some tasks completed", ["daily"], "contrary"),
             "facets": ["education", "adaptive-function"]},
            {**link("claimant-account", "Reported barriers", ["account", "daily"]),
             "contextualRoles": {"daily": "daily-function"}, "facets": ["social"]},
        ])
        self.scope["authorized_records"]["account"] = {"claimant-account"}
        return row

    def test_reintegration_round_trip_preserves_uncertainty_and_contrary_evidence(self):
        row = self._add_reintegration()
        typed = MatrixTransport.model_validate(self.matrix)
        self.assertEqual(MatrixTransport.model_validate_json(typed.model_dump_json(exclude_unset=True))
                         .model_dump(mode="json", exclude_unset=True), self.matrix)
        records = project(self.matrix, **self.scope)
        self.assertNotIn("reintegration", records[0]["matrix"])
        proposal = records[-1]["matrix"]
        self.assertEqual(proposal["origin"], "proposed")
        self.assertEqual(proposal["reintegration"], row["reintegration"])
        contrary, claimant = proposal["columns"]["daily"]
        self.assertEqual(contrary["stance"], "contrary")
        self.assertEqual(contrary["facets"], ["education", "adaptive-function"])
        self.assertEqual(claimant["role"], "claimant-account")
        self.assertEqual(claimant["contextualRoles"], {"daily": "daily-function"})
        self.assertEqual(claimant["refs"], ["account", "daily"])

    def test_reintegration_rejects_missing_coverage_and_authority_promotion(self):
        self._add_reintegration()
        mutations = [
            lambda row: row["reintegration"]["gaps"].pop("occupation"),
            lambda row: row["reintegration"].update(status="clinical-finding"),
            lambda row: row["reintegration"].update(causation="established"),
            lambda row: row["reintegration"].update(permanence="permanent"),
            lambda row: row["reintegration"].update(legalApplicability="qualified"),
            lambda row: row["reintegration"].update(rating=35),
            lambda row: row["links"][1].update(facets=["education", "education"]),
            lambda row: row["links"][1].update(facets=["unspecified"]),
            lambda row: row.pop("reintegration"),
            lambda row: row.update(origin="report-item", links=self.matrix["rows"][1]["links"]),
        ]
        for index, mutate in enumerate(mutations):
            matrix = copy.deepcopy(self.matrix)
            mutate(matrix["rows"][0])
            with self.subTest(index=index), self.assertRaises(subprocess.CalledProcessError):
                workbench.cue_validate(matrix, "#ReportReviewMatrix")

    def test_reintegration_claimant_account_cannot_be_authorized_as_clinical_evidence(self):
        self._add_reintegration()
        self.scope["authorized_records"]["account"] = {"clinical-assessment"}
        with self.assertRaises(PermissionError):
            project(self.matrix, **self.scope)


if __name__ == "__main__":
    unittest.main(verbosity=2)
