"""Rendering integration tests (task 9.3).

These tests drive the real Chromium renderer. They skip, with a reason, when
the private fonts or Chromium are unavailable.
"""

import io
import os
import re
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import fitz
from fontTools.ttLib import TTFont
from playwright.sync_api import sync_playwright

from . import render as render_module
from .render import MASTER, fonts, render
from .sample import sample

MALAYALAM = re.compile("[\u0d00-\u0d7f]")


def unavailable():
    """Return a reason string when rendering cannot run here, else None."""
    try:
        fonts(os.getenv("DIGITIZE_FONTS", ""))
    except (ValueError, OSError) as error:
        return "fonts unavailable: " + str(error)
    try:
        with sync_playwright() as pw:
            pw.chromium.launch(
                executable_path=os.getenv("DIGITIZE_CHROMIUM") or None
            ).close()
    except Exception as error:  # noqa: BLE001 - any launch failure means skip
        return "Chromium unavailable: " + str(error).splitlines()[0]
    return None


REASON = unavailable()


@unittest.skipIf(REASON is not None, REASON or "")
class RenderIntegration(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.w = Path(tmp.name).resolve()
        self.pdf = self.w / "draft.pdf"
        self.d = sample(("en",))

    def pages(self):
        with fitz.open(self.pdf) as d:
            return [p.get_text() for p in d]

    def test_english_only_cover_has_both_instruction_sets(self):
        report = render(self.d, self.w, self.pdf)
        pages = self.pages()
        self.assertEqual(report["pages"], len(pages))
        self.assertGreater(len(pages), 1)
        self.assertIn(MASTER["en"][0], pages[0])
        self.assertRegex(pages[0], MALAYALAM)
        for text in pages[1:]:
            self.assertNotRegex(text, MALAYALAM)
        body = "\n".join(pages[1:])
        self.assertIn("Simplify", body)
        self.assertIn("Find the derivative", body)

    def test_cover_fits_page_one(self):
        render(self.d, self.w, self.pdf)
        with fitz.open(self.pdf) as d:
            last = max(b[3] for b in d[0].get_text("blocks") if MALAYALAM.search(b[4]))
            self.assertLess(last, d[0].rect.height)
            self.assertNotIn("Simplify", d[0].get_text())

    def test_cover_overflow_raises(self):
        longer = MASTER["en"] + ["Additional instruction line. " * 8] * 30
        with (
            patch.dict(render_module.MASTER, {"en": longer}),
            self.assertRaisesRegex(ValueError, "Cover instructions overflow"),
        ):
            render(self.d, self.w, self.pdf)
        self.assertFalse(self.pdf.exists())

    def test_printing_code_and_branding_absent(self):
        self.d["code"] = "FY424"
        self.d["meta"]["code"] = "FY424"
        render(self.d, self.w, self.pdf)
        text = "\n".join(self.pages())
        self.assertNotIn("FY424", text)
        self.assertNotIn("AnanthuStudy", text)

    def test_malayalam_font_embedded_and_all_fonts_expected(self):
        report = render(self.d, self.w, self.pdf)
        self.assertTrue(any("NotoSerifMalayalam" in f for f in report["embedded"]))
        with fitz.open(self.pdf) as d:
            for page in d:
                for _, ext, _, name, *_ in page.get_fonts():
                    self.assertNotEqual(ext, "n/a", name)

    def test_previews_pto_and_page_numbers(self):
        self.d["blocks"] = self.d["blocks"][:1] + [
            {
                "kind": "question",
                "lang": "en",
                "number": n,
                "text": "Explain the idea in detail. " * 40,
            }
            for n in range(1, 14)
        ]
        report = render(self.d, self.w, self.pdf)
        pages = self.pages()
        self.assertGreaterEqual(len(pages), 3)
        for i in range(1, report["pages"] + 1):
            self.assertTrue((self.w / f"preview-{i:02}.png").is_file())
        for i, text in enumerate(pages):
            lines = [x.strip() for x in text.splitlines()]
            self.assertIn(str(i + 1), lines)
            final = i == len(pages) - 1
            self.assertEqual("P.T.O." in lines, i % 2 == 0 and not final, i)

    def test_question_taller_than_a_page_continues(self):
        parts = [
            {
                "kind": "part",
                "label": c,
                "text": "Derive the result step by step. " * 25,
            }
            for c in "abcdef"
        ]
        self.d["blocks"] = self.d["blocks"][:1] + [
            {
                "kind": "question",
                "lang": "en",
                "number": 1,
                "text": "Answer.",
                "parts": parts,
            }
        ]
        report = render(self.d, self.w, self.pdf)
        self.assertGreaterEqual(report["pages"], 3)
        body = " ".join(" ".join(self.pages()[1:]).split())
        self.assertEqual(body.count("Derive the result"), 6 * 25)

    def test_missing_glyph_fails(self):
        self.d["blocks"][1]["text"] += " \u4e2d"
        with self.assertRaisesRegex(ValueError, "Unsupported glyphs"):
            render(self.d, self.w, self.pdf)

    def copy_fonts(self):
        target = self.w / "fonts"
        shutil.copytree(os.getenv("DIGITIZE_FONTS"), target)
        return target

    @unittest.skipUnless(os.getenv("DIGITIZE_FONTS"), "DIGITIZE_FONTS not set")
    def test_missing_font_names_file(self):
        target = self.copy_fonts()
        (target / "LiberationSerif-Bold.ttf").unlink()
        with (
            patch.dict(os.environ, {"DIGITIZE_FONTS": str(target)}),
            self.assertRaisesRegex(ValueError, "LiberationSerif-Bold.ttf"),
        ):
            render(self.d, self.w, self.pdf)

    @unittest.skipUnless(os.getenv("DIGITIZE_FONTS"), "DIGITIZE_FONTS not set")
    def test_wrong_font_identity_fails(self):
        target = self.copy_fonts()
        shutil.copyfile(
            target / "LiberationSerif-Italic.ttf", target / "LiberationSerif-Bold.ttf"
        )
        with (
            patch.dict(os.environ, {"DIGITIZE_FONTS": str(target)}),
            self.assertRaisesRegex(ValueError, "Wrong font"),
        ):
            render(self.d, self.w, self.pdf)

    @unittest.skipUnless(os.getenv("DIGITIZE_FONTS"), "DIGITIZE_FONTS not set")
    def test_unexpected_font_in_output_fails(self):
        css, codes, hashes = fonts(os.getenv("DIGITIZE_FONTS"))
        with TTFont(Path(os.environ["DIGITIZE_FONTS"]) / "DejaVuSans.ttf") as f:
            for record in f["name"].names:
                if record.nameID in (1, 4, 6, 16):
                    record.string = "RogueFont"
            buffer = io.BytesIO()
            f.save(buffer)
        rogue = render_module.data(buffer.getvalue(), "font/ttf")
        css += (
            "@font-face{font-family:Rogue;src:url("
            + rogue
            + ")}.q,.q *{font-family:Rogue}"
        )
        with (
            patch.object(render_module, "fonts", lambda _: (css, codes, hashes)),
            self.assertRaisesRegex(ValueError, "Unexpected font"),
        ):
            render(self.d, self.w, self.pdf)


if __name__ == "__main__":
    unittest.main()
