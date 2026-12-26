"""Tests that extraction groups lines into questions, parts and flags overlaps."""

import tempfile
import unittest
from pathlib import Path

import fitz

from .extract import extract
from .render import MASTER
from .review import instruction_conflicts


def build(path, pages):
    with fitz.open() as d:
        for items in pages:
            page = d.new_page()
            for y, text in items:
                page.insert_text((50, y), text, fontsize=11)
        d.save(path)


class Grouping(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        base = Path(tmp.name).resolve()
        self.w = base / "private"
        self.w.mkdir()
        self.pdf = base / "g.pdf"
        build(
            self.pdf,
            [
                [(100, "General instructions " * 3)],
                [
                    (100, "1. Name the device that converts light into electric"),
                    (115, "current and state the principle it uses (2)"),
                    (140, "(a) Define the unit of charge. (1)"),
                    (170, "2. Explain the working of a simple pendulum in detail"),
                ],
                [
                    (100, "and give its period for small oscillations here."),
                    (130, "Join now for more papers"),
                ],
            ],
        )

    def test_multiline_parts_and_cross_page_continuation(self):
        doc = extract(self.pdf, self.w)
        q = [b for b in doc["blocks"] if b["kind"] == "question"]
        self.assertEqual([b["number"] for b in q], [1, 2])
        self.assertIn("current and state the principle", q[0]["text"])
        self.assertEqual(q[0]["score"], "(2)")
        self.assertEqual(q[0]["parts"][0]["label"], "a")
        self.assertEqual(q[1]["pages"], [2, 3])
        self.assertTrue((self.w / q[0]["crop"]).is_file())
        self.assertIn("Join now", doc["rights"]["marks"])
        self.assertTrue(doc["source_instructions"] == doc["instructions"])


class InstructionConflicts(unittest.TestCase):
    def doc(self, *lines):
        return {
            "source_instructions": {"en": list(lines)},
            "meta": {"duration": "2 Hours"},
        }

    def test_template_text_has_no_conflict(self):
        self.assertEqual(instruction_conflicts(self.doc(*MASTER["en"])), [])

    def test_cool_off_calculator_and_duration_differences(self):
        found = instruction_conflicts(
            self.doc(
                "There is a `Cool-off time' of 20 minutes in addition to the writing time.",
                "Calculators are not allowed.",
                "Writing time is 3 hours.",
            )
        )
        self.assertEqual(len(found), 3)


if __name__ == "__main__":
    unittest.main()
