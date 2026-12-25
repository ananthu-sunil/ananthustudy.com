"""Unit tests for language mode and dormant Malayalam processing."""

import os
import tempfile
import unittest
from argparse import Namespace
from pathlib import Path
from unittest.mock import patch

import cv2
import fitz
import numpy as np

from . import config
from .__main__ import process
from .extract import extract
from .review import content_digest, load, verify, write
from .sample import sample


def checked(doc, w):
    for block in doc["blocks"]:
        block["checked"] = content_digest(block, w)
    return doc


class LanguageMode(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name).resolve()
        self.w = self.base / "private"
        self.w.mkdir()
        self.pdf = self.w / "draft.pdf"

    def args(self, **kw):
        return Namespace(question_languages=None, lang=None, **kw)

    def scanned_pdf(self):
        im = np.full((1100, 800), 255, np.uint8)
        cv2.putText(
            im, "1. Find the speed", (50, 400), cv2.FONT_HERSHEY_SIMPLEX, 1, 0, 2
        )
        path = self.base / "scan.pdf"
        with fitz.open() as d:
            p = d.new_page()
            p.insert_image(p.rect, stream=cv2.imencode(".png", im)[1].tobytes())
            d.save(path)
        return path

    def ocr_languages_used(self, langs):
        seen = []

        def fake(args, data):
            if "osd" in args:
                raise ValueError("no orientation")
            seen.append(args[args.index("-l") + 1])
            return ""

        with patch("digitize_tool.extract.tool", side_effect=fake):
            extract(self.scanned_pdf(), self.w, langs, 1600)
        return seen

    def test_default_is_english(self):
        self.assertEqual(config.parse_languages(None), ("en",))
        self.assertEqual(config.resolve(None, None), ("en",))
        self.assertFalse(config.ENABLE_MALAYALAM_QUESTIONS)

    def test_environment_variable_has_no_effect(self):
        with patch.dict(os.environ, {"DIGITIZE_LANGUAGES": "en,ml"}):
            self.assertEqual(config.resolve(None, None), ("en",))
            with patch("digitize_tool.__main__.produce", return_value={}):
                process(self.args(), self.w, None, self.pdf, "sample")
        self.assertEqual(load(self.w, "document")["question_languages"], ["en"])

    def test_workspace_mode_mismatch_refused(self):
        write(self.w, "document", sample(("en",)))
        with self.assertRaisesRegex(ValueError, "requested"):
            verify(self.w, self.pdf, ("en", "ml"))
        write(self.w, "document", sample(("en", "ml")))
        with self.assertRaisesRegex(ValueError, "requested"):
            verify(self.w, self.pdf, ("en",))
        with self.assertRaisesRegex(ValueError, "requested"):
            process(self.args(), self.w, None, self.pdf, "verify")

    def test_tesseract_receives_english_only_in_en_mode(self):
        self.assertEqual(config.ocr_languages(("en",)), "eng")
        seen = self.ocr_languages_used(("en",))
        self.assertTrue(seen)
        self.assertEqual(set(seen), {"eng"})

    def test_tesseract_receives_malayalam_in_bilingual_mode(self):
        self.assertEqual(config.ocr_languages(("en", "ml")), "eng+mal")
        seen = self.ocr_languages_used(("en", "ml"))
        self.assertTrue(seen)
        self.assertEqual(set(seen), {"eng+mal"})

    def test_bilingual_sample_verifies_in_bilingual_mode(self):
        write(self.w, "document", checked(sample(("en", "ml")), self.w))
        report = verify(self.w, self.pdf, ("en", "ml"))
        self.assertEqual(report["structural_errors"], [])
        self.assertEqual(report["critical"], 0)
        self.assertEqual(len(load(self.w, "malayalam")["items"]), 3)

    def test_english_only_document_passes_without_malayalam(self):
        doc = checked(sample(("en",)), self.w)
        self.assertFalse([b for b in doc["blocks"] if b["lang"] == "ml"])
        write(self.w, "document", doc)
        report = verify(self.w, self.pdf, ("en",))
        self.assertEqual(report["structural_errors"], [])
        self.assertEqual(report["critical"], 0)
        self.assertEqual(load(self.w, "malayalam")["items"], [])

    def test_question_count_counts_each_number_once(self):
        for langs in (("en",), ("en", "ml")):
            write(self.w, "document", sample(langs))
            self.assertEqual(verify(self.w, self.pdf, langs)["questions"], 2)


if __name__ == "__main__":
    unittest.main()
