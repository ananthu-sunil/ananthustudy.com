"""Tests for script classification and English filtering in extraction."""

import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import fitz

from .extract import extract, region_language, script

MALAYALAM = "ഭൗതികശാസ്ത്രം ചോദ്യം"


def font():
    path = Path(os.environ.get("DIGITIZE_FONTS", "")) / "NotoSerifMalayalam-Regular.ttf"
    return path if path.is_file() else None


class Script(unittest.TestCase):
    def test_script_classes(self):
        self.assertEqual(script("Find the speed of the car"), "en")
        self.assertEqual(script(MALAYALAM), "ml")
        for text in ("v = 20 m/s", "x² + 3x = 0", "12", "", "ഭൗ F = ma"):
            self.assertEqual(script(text), "neutral", text)

    def test_region_language_uses_majority(self):
        lines = [{"text": MALAYALAM}, {"text": "F = ma"}, {"text": "ok"}]
        self.assertEqual(region_language(lines), "ml")
        self.assertEqual(region_language([{"text": "12"}]), "en")
        self.assertEqual(region_language([]), "en")


@unittest.skipUnless(font(), "Malayalam font directory not configured")
class SideBySide(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        base = Path(tmp.name).resolve()
        self.w = base / "private"
        self.w.mkdir()
        self.pdf = base / "two.pdf"
        with fitz.open() as d:
            d.new_page().insert_text((50, 100), "General instructions " * 3)
            p = d.new_page()
            p.draw_line((297, 90), (297, 760), width=1.5)
            p.insert_font("ml", str(font()))
            en = [
                (100, "1. Find the speed of the car."),
                (130, "v = 20 m/s"),
                (200, "2. Compare the two readings given."),
            ]
            ml = [
                (100, "1. " + MALAYALAM),
                (130, "v = 20 m/s"),
                (200, "2. " + MALAYALAM),
                (230, "x = 5 + 3"),
            ]
            for y, t in en:
                p.insert_text((40, y), t, fontsize=11)
            for y, t in ml:
                p.insert_text((310, y), t, fontsize=11, fontname="ml")
            d.save(self.pdf)

    def test_malayalam_excluded_and_shared_math_kept(self):
        doc = extract(self.pdf, self.w, ("en",), 1600)
        self.assertEqual(doc["languages"], ["en"])
        self.assertFalse([b for b in doc["blocks"] if b["lang"] == "ml"])
        texts = " ".join(b.get("candidate") or b["text"] for b in doc["blocks"])
        self.assertNotIn("ഭൗ", texts)
        shared = [b for b in doc["blocks"] if b.get("shared")]
        # "v = 20 m/s" is already in English question 1; "x = 5 + 3" is new.
        self.assertEqual([b["candidate"] for b in shared], ["x = 5 + 3"])
        self.assertEqual(shared[0]["question"], 2)
        self.assertTrue(shared[0]["unresolved"])
        self.assertTrue((self.w / shared[0]["crop"]).is_file())

    def test_bilingual_mode_keeps_malayalam(self):
        with patch("digitize_tool.extract.tool", side_effect=AssertionError):
            doc = extract(self.pdf, self.w, ("en", "ml"), 1600)
        self.assertEqual(sorted(doc["languages"]), ["en", "ml"])
        self.assertFalse([b for b in doc["blocks"] if b.get("shared")])


if __name__ == "__main__":
    unittest.main()
