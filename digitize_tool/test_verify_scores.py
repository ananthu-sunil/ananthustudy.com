"""Example tests for score, section and numbering validation in verify."""

import tempfile
import unittest
from pathlib import Path

from .review import load, verify, write
from .sample import sample


class VerifyScores(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.w = Path(tmp.name).resolve()
        self.pdf = self.w / "draft.pdf"
        self.d = sample(("en",))
        self.d["sections"][0]["printed"] = "2 x 2 = 4"

    def errors(self):
        write(self.w, "document", self.d)
        return verify(self.w, self.pdf)["structural_errors"]

    def has(self, text):
        return any(text in e for e in self.errors())

    def test_baseline_has_no_score_errors(self):
        errs = self.errors()
        self.assertEqual(
            [e for e in errs if "score" in e or "section" in e or "numbering" in e],
            [],
        )

    def test_wrong_printed_equation(self):
        self.d["sections"][0]["printed"] = "5 x 8 = 15"
        self.assertTrue(self.has("printed equation is wrong"))

    def test_printed_equation_must_match_rule(self):
        self.d["sections"][0]["printed"] = "3 x 2 = 6"
        self.assertTrue(self.has("differs from take"))
        self.d["sections"][0]["printed"] = "2 x 3 = 6"
        self.assertTrue(self.has("differ from points"))

    def test_question_score_must_match_section_points(self):
        self.d["blocks"][1]["score"] = "(3)"
        self.assertIn("score 1", self.errors())
        self.d["blocks"][1]["score"] = "(2)"
        self.assertNotIn("score 1", self.errors())

    def test_fractional_scores(self):
        self.d["sections"][0].update(points=1.5, take=2, printed="2 x 1.5 = 3")
        self.d["meta"]["maximum"] = 3
        self.d["blocks"][1]["score"] = "1½"
        self.assertFalse(self.has("score 1"))
        self.d["sections"][0].update(points=0.5, printed=None)
        self.d["meta"]["maximum"] = 1
        self.d["blocks"][1]["score"] = "½"
        self.assertNotIn("score 1", self.errors())

    def test_part_sum_mismatch(self):
        q = self.d["blocks"][1]
        q["score"] = "2"
        q["parts"] = [{"label": "a", "text": "A", "score": "1"}]
        self.assertTrue(self.has("part score 1"))
        q["parts"].append({"label": "b", "text": "B", "score": "1"})
        self.assertFalse(self.has("part score 1"))

    def test_or_alternative_score(self):
        q = self.d["blocks"][1]
        q["score"] = "2"
        q["alternatives"] = [{"text": "Other", "score": "3"}]
        self.assertTrue(self.has("alternative score 1"))
        q["alternatives"][0]["score"] = "2"
        self.assertFalse(self.has("alternative score 1"))

    def test_unsupported_score_is_p0_item(self):
        self.d["blocks"][1]["score"] = "two marks"
        write(self.w, "document", self.d)
        verify(self.w, self.pdf)
        items = load(self.w, "review")
        self.assertTrue(
            any(
                i["priority"] == "P0" and "Unsupported score" in i["reason"]
                for i in items
            )
        )

    def test_optional_section_maximum(self):
        self.d["sections"] = [{"first": 1, "last": 2, "take": 1, "points": 2}]
        self.assertTrue(self.has("maximum score mismatch"))
        self.d["meta"]["maximum"] = 2
        self.assertFalse(self.has("maximum score mismatch"))

    def test_maximum_independent_of_printed_scores(self):
        self.d["blocks"][1]["score"] = "2"
        self.d["blocks"][2]["score"] = "2"
        self.d["meta"]["maximum"] = 5
        self.assertTrue(self.has("maximum score mismatch"))

    def test_section_order(self):
        self.d["sections"][0]["first"] = 2
        self.assertTrue(self.has("section order"))

    def test_missing_duplicate_and_outside_numbers(self):
        self.d["blocks"][2]["number"] = 1
        errs = self.errors()
        self.assertIn("en missing questions: 2", errs)
        self.assertIn("en duplicate questions: 1", errs)
        self.d["blocks"][2]["number"] = 7
        errs = self.errors()
        self.assertIn("en questions outside sections: 7", errs)

    def test_signoff_blocked_by_structural_error(self):
        self.d["blocks"][1]["score"] = "(3)"
        write(self.w, "document", self.d)
        report = verify(self.w, self.pdf)
        self.assertFalse(report["ready_for_review"])
        self.assertFalse(report["academically_verified"])


if __name__ == "__main__":
    unittest.main()
