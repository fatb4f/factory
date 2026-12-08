"""Source coverage, scope and Review Desk regression tests with synthetic case rows."""

import unittest
from collections import Counter
from copy import deepcopy
from unittest.mock import patch

import ivac_annex_corpus as corpus
from ivac_annex_review_desk import enrich


class AnnexTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.model, cls.url = corpus.verified()
        cls.data = cls.model.model_dump(mode="json", exclude_unset=True)
        cls.blocks = cls.data["blocks"]
        cls.snapshot = {
            "format": "review-desk/1",
            "sections": {
                "Sequela units": [
                    {"id": "Sequela units/" + u["number"], "links": []}
                    for u in cls.data["units"]
                ]
            },
        }

    def test_partition(self):
        c = corpus.sources.read_json(
            corpus.sources.DATA / "annex-i-2021.candidate.json"
        )
        text = corpus.sources.verify_acquisition(c["acquisition"])
        start = c["annex"]["start"]
        end = text.rindex("\n", 0, text.index("ANNEXE III", start)) + 1
        self.assertEqual(
            "".join(
                p["citation"]["exactText"] for b in self.blocks for p in b["passages"]
            ),
            text[start:end],
        )
        self.assertEqual(
            Counter(u["kind"] for u in self.data["units"]),
            {"functional": 40, "aesthetic": 8},
        )
        marks = [
            m
            for b in self.blocks
            if b["annex"] == "I"
            for p in b["passages"]
            for m in p["marks"]
        ]
        self.assertEqual(sum("percentageText" in m for m in marks), 339)
        self.assertIn("0.5", [m.get("percentageText") for m in marks])
        self.assertTrue(
            any(
                m.get("layoutAmbiguous") and "5956" in m["citation"]["exactText"]
                for m in marks
            )
        )
        self.assertFalse(any(b["ratings"] for b in self.blocks if b["annex"] == "I"))

    def test_decimal_severity_and_joint_reference(self):
        marks = [m for b in self.blocks for p in b["passages"] for m in p["marks"]]
        decimals = [
            m
            for m in marks
            if m["kind"] == "severity" and m["citation"]["exactText"].endswith("0,5")
        ]
        self.assertEqual(len(decimals), 3)
        self.assertIn("GRAVITÉ 0,5", [m["citation"]["exactText"] for m in decimals])
        for mark in decimals:
            self.assertTrue(mark["layoutAmbiguous"])
            self.assertNotIn("severityNumber", mark)
        joint = [
            m["titleTargets"]
            for m in marks
            if m["citation"]["exactText"] == "Titres VIII et IX"
        ]
        self.assertIn(["VIII", "IX"], joint)

    def test_titles_and_wrapped_ratings(self):
        titles = [b for b in self.blocks if b["annex"] == "II" and b["owners"]]
        self.assertEqual([t for b in titles for t in b["owners"]], corpus.TITLES)
        self.assertEqual(
            [len(b["ratings"]) for b in titles], [29, 37, 26, 25, 35, 38, 45, 4, 56, 24]
        )
        scores = {
            r["citation"]["exactText"].strip(): r["score"]
            for b in titles
            for r in b["ratings"]
        }
        self.assertTrue(
            any(
                s.startswith("Fracture de l’orbite\n") and n == 3
                for s, n in scores.items()
            )
        )
        self.assertFalse(any("GAZETTE" in s for s in scores))
        self.assertEqual(titles[5]["owners"], ["VI", "VII"])

    def test_tampering(self):
        # Source and index were validated in setUpClass. Isolate the replay check.
        with (
            patch.object(corpus.schedule, "verify"),
            patch.object(corpus, "project", return_value=self.data),
        ):
            for change in ("score", "missing", "promotion"):
                bad = deepcopy(self.data)
                if change == "score":
                    bad["blocks"][-1]["ratings"][0]["score"] = 1
                elif change == "missing":
                    bad["blocks"].pop()
                else:
                    bad["semantics"] = "reviewed"
                with self.assertRaises(ValueError):
                    corpus.verified(bad)

    def test_projection(self):
        desk = enrich(deepcopy(self.snapshot), self.model, self.url)
        rows = [x for group in desk["sections"].values() for x in group]
        ids = {x["id"] for x in rows}
        self.assertEqual(len(ids), len(rows))
        self.assertTrue(all(set(x["links"]) <= ids for x in rows))
        self.assertTrue(all(x["links"] for x in desk["sections"]["Sequela units"]))
        self.assertIn(
            "Annex sources/title-XII",
            next(x for x in rows if x["id"] == "Annex sources/title-X")["links"],
        )
        with self.assertRaises(ValueError):
            enrich(desk, self.model, self.url)
        bad = deepcopy(self.snapshot)
        bad["sections"]["Sequela units"].pop()
        with self.assertRaises(ValueError):
            enrich(bad, self.model, self.url)


if __name__ == "__main__":
    unittest.main()
