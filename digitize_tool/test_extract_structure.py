"""Example tests for extraction structure on synthetic native PDFs."""

import os
import tempfile
import unittest
from pathlib import Path

import fitz

from .extract import extract
from .review import numbering_errors

# "Find the speed of the vehicle" in Malayalam.
MALAYALAM = "\u0d35\u0d3e\u0d39\u0d28\u0d24\u0d4d\u0d24\u0d3f\u0d28\u0d4d\u0d31\u0d46 \u0d35\u0d47\u0d17\u0d02 \u0d15\u0d23\u0d4d\u0d1f\u0d46\u0d24\u0d4d\u0d24\u0d41\u0d15"


def font():
    path = Path(os.environ.get("DIGITIZE_FONTS", "")) / "NotoSerifMalayalam-Regular.ttf"
    return path if path.is_file() else None


class Base(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        base = Path(tmp.name).resolve()
        self.w = base / "private"
        self.w.mkdir()
        self.pdf = base / "s.pdf"

    def save(self, pages, split=False):
        """Each page is a list of ``(x, y, text, is_malayalam)``."""
        with fitz.open() as d:
            d.new_page().insert_text((50, 100), "General instructions " * 3)
            for items in pages:
                p = d.new_page()
                # Pages under 35 characters of text are sent to OCR.
                p.insert_text((50, 700), "Page filler text " * 4, fontsize=8)
                if split:
                    p.draw_line((297, 90), (297, 760), width=1.5)
                if any(i[3] for i in items):
                    p.insert_font("ml", str(font()))
                for x, y, text, ml in items:
                    if ml:
                        p.insert_text((x, y), text, fontsize=11, fontname="ml")
                    else:
                        p.insert_text((x, y), text, fontsize=11)
            d.save(self.pdf)

    def blocks(self, doc, lang="en", kind="question"):
        return [b for b in doc["blocks"] if b["lang"] == lang and b["kind"] == kind]


class EnglishStructure(Base):
    def test_parts_options_or_scores_continuation_and_watermark(self):
        page1 = [
            (50, 100, "1. Name the device that converts light into electric", False),
            (50, 115, "current and state the principle it uses (2)", False),
            (50, 140, "(a) Define the unit of charge. (1)", False),
            (50, 155, "(b) State Ohm's law. (1)", False),
            (50, 185, "2. Choose the correct answer for the given circuit", False),
            (50, 200, "(A) increases", False),
            (50, 215, "(B) decreases", False),
            (50, 230, "(C) stays constant", False),
            (50, 245, "(D) becomes zero", False),
            (
                50,
                275,
                "3. Explain the working of a simple pendulum in detail (3)",
                False,
            ),
            (50, 290, "OR", False),
            (
                50,
                305,
                "3. Describe the working of a loaded spring in detail (3)",
                False,
            ),
            (50, 340, "4. State the law of reflection of light and give", False),
            (50, 400, "Join now for more papers", False),
        ]
        page2 = [(50, 100, "an example from daily life. (2)", False)]
        self.save([page1, page2])
        doc = extract(self.pdf, self.w)
        q = {b["number"]: b for b in self.blocks(doc)}
        self.assertEqual(sorted(q), [1, 2, 3, 4])

        self.assertEqual(q[1]["score"], "(2)")
        self.assertIn("current and state the principle", q[1]["text"])
        self.assertNotIn("(2)", q[1]["text"])
        self.assertEqual([p["label"] for p in q[1]["parts"]], ["a", "b"])
        self.assertEqual([p["score"] for p in q[1]["parts"]], ["(1)", "(1)"])

        self.assertEqual([o["label"] for o in q[2]["options"]], ["A", "B", "C", "D"])
        self.assertNotIn("parts", q[2])

        self.assertEqual(len(q[3]["alternatives"]), 1)
        self.assertEqual(q[3]["alternatives"][0]["score"], "(3)")
        self.assertIn("loaded spring", q[3]["alternatives"][0]["text"])

        self.assertEqual(q[4]["pages"], [2, 3])
        self.assertIn("an example from daily life", q[4]["text"])
        self.assertEqual(q[4]["score"], "(2)")

        everything = repr(doc["blocks"])
        self.assertNotIn("Join now", everything)
        self.assertIn("Join now", doc["rights"]["marks"])

    def test_missing_english_question_is_reported(self):
        self.save(
            [
                [
                    (
                        50,
                        100,
                        "1. Name the device that converts light into power",
                        False,
                    ),
                    (
                        50,
                        140,
                        "3. Explain the working of a simple pendulum here",
                        False,
                    ),
                ]
            ]
        )
        doc = extract(self.pdf, self.w)
        found = numbering_errors("en", doc["blocks"], [1, 2, 3])
        self.assertIn("en missing questions: 2", found)


@unittest.skipUnless(font(), "Malayalam font directory not configured")
class BilingualLayouts(Base):
    def test_side_by_side_columns_group_each_language_separately(self):
        items = [
            (40, 100, "1. Find the speed of the car. (2)", False),
            (40, 130, "2. Compare the two readings given. (1)", False),
            (310, 100, "1. " + MALAYALAM + " (2)", True),
            (310, 130, "2. " + MALAYALAM + " (1)", True),
        ]
        self.save([items], split=True)
        doc = extract(self.pdf, self.w, ("en", "ml"), 1600)
        self.assertEqual(sorted(doc["languages"]), ["en", "ml"])
        for lang in ("en", "ml"):
            qs = self.blocks(doc, lang)
            self.assertEqual([b["number"] for b in qs], [1, 2], lang)
            self.assertEqual([b["score"] for b in qs], ["(2)", "(1)"], lang)
        self.assertNotIn(
            "Find the speed", " ".join(b["text"] for b in self.blocks(doc, "ml"))
        )

    def test_alternating_language_pages(self):
        en = [(50, 100, "1. Find the speed of the car. (2)", False)]
        ml = [(50, 100, "1. " + MALAYALAM + " (2)", True)]
        en2 = [(50, 100, "2. Compare the two readings given. (1)", False)]
        self.save([en, ml, en2])
        doc = extract(self.pdf, self.w, ("en", "ml"), 1600)
        self.assertEqual([b["number"] for b in self.blocks(doc, "en")], [1, 2])
        self.assertEqual([b["page"] for b in self.blocks(doc, "en")], [2, 4])
        ml_q = self.blocks(doc, "ml")
        self.assertEqual([(b["number"], b["page"]) for b in ml_q], [(1, 3)])

    def test_english_only_mode_omits_malayalam_and_flags_missing_english(self):
        # English question 2 is printed only in the Malayalam column.
        items = [
            (40, 100, "1. Find the speed of the car. (2)", False),
            (310, 100, "1. " + MALAYALAM, True),
            (310, 130, "2. " + MALAYALAM, True),
        ]
        self.save([items], split=True)
        doc = extract(self.pdf, self.w, ("en",), 1600)
        self.assertFalse(self.blocks(doc, "ml"))
        self.assertIn(
            "en missing questions: 2",
            numbering_errors("en", doc["blocks"], [1, 2]),
        )


if __name__ == "__main__":
    unittest.main()
