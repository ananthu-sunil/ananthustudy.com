import tempfile
import unittest
from argparse import Namespace
from pathlib import Path
from unittest.mock import patch

import cv2
import fitz
import numpy as np
from pypdf import PdfWriter
from pypdf.generic import NameObject

from .__main__ import private, process, produce, run
from .extract import (
    classify,
    digest,
    extract,
    layout,
    metadata,
    section_rule,
    unreliable,
)
from .render import asset, fonts, heading, mathml, render
from .review import content_digest, load, verify, write
from .sample import sample
from .testenv import needs_fonts


class Engine(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name).resolve()
        self.inbox = self.base / "in"
        self.inbox.mkdir()
        self.path = self.inbox / "March-2022.pdf"
        self.w = self.base / "private"
        self.w.mkdir()
        self.pdf = self.w / "draft.pdf"
        self.d = sample()
        self.a = Namespace(
            input=self.inbox,
            work=self.w,
            output=None,
            lang="eng",
            mb=24,
            pages=20,
            pixels=1600,
            dry_run=False,
            action="batch",
            state=None,
            reviewer="Tester",
            inbox=self.inbox,
        )
        with fitz.open() as d:
            d.new_page().insert_text(
                (60, 80),
                "FIRST YEAR HIGHER SECONDARY EXAMINATION, JUNE 2022\nPHYSICS\nTime : 2 Hours\nMaximum : 2 Scores\nGeneral Instructions to Candidates :\nRead every question.",
            )
            d.new_page().insert_text(
                (60, 80),
                "Answer any 1 question from 1 to 2. Each carries 2 scores.\n1. Write the expression for kinetic energy.\n2. Compare 0.02 and 0.2.",
            )
            d.save(self.path)

    def bilingual(self):
        return Namespace(
            **{**vars(self.a), "question_languages": "en,ml", "lang": None}
        )

    def test_geometry(self):
        im = np.full((1200, 800), 255, np.uint8)
        self.assertFalse(layout(im))
        im[:, 394:397] = 0
        self.assertAlmostEqual(layout(im), 396, delta=4)

    def test_legacy(self):
        self.assertTrue(unreliable("x" * 80 + "\uf112"))
        self.assertFalse(unreliable("യൂണികോഡ് " * 10))

    def test_parse(self):
        m, proof, conflicts = metadata(
            "FIRST YEAR HIGHER SECONDARY EXAMINATION, JUNE 2022\nPHYSICS", self.path
        )
        self.assertEqual(m["month"], "JUNE")
        self.assertIn("month", conflicts)
        self.assertEqual(len(proof["month"]), 2)
        self.assertIn("FIRST YEAR", heading(m))
        self.assertIn("SECOND YEAR", heading(self.d["meta"]))

    def test_native(self):
        with patch("digitize_tool.extract.tool", side_effect=AssertionError):
            doc = extract(self.path, self.w)
        self.assertEqual(doc["sections"][0]["take"], 1)
        self.assertEqual(doc["blocks"][-1]["candidate"], "2. Compare 0.02 and 0.2.")
        self.assertTrue(asset(self.w, doc["blocks"][-1]["asset"]).exists())

    def test_scan_mixed(self):
        im = np.full((1100, 800), 255, np.uint8)
        cv2.putText(
            im, "3. Find the speed", (50, 400), cv2.FONT_HERSHEY_SIMPLEX, 1, 0, 2
        )
        cv2.rectangle(im, (120, 500), (500, 800), 0, 3)
        cv2.line(im, (120, 700), (500, 600), 0, 3)
        with fitz.open(self.path) as d:
            p = d.new_page()
            p.insert_image(p.rect, stream=cv2.imencode(".png", im)[1].tobytes())
            path = self.inbox / "mixed.pdf"
            d.save(path)
        doc = extract(path, self.w, ("en",), 1600)
        self.assertEqual(
            [p["adapter"] for p in doc["pages"]], ["native", "native", "ocr"]
        )
        self.assertTrue(doc["pages"][2]["figures"])

    def test_bad_source(self):
        self.path.write_bytes(b"bad")
        with self.assertRaises(ValueError):
            extract(self.path, self.w)
        w = PdfWriter()
        w.add_blank_page(500, 600)
        w.root_object[NameObject("/OpenAction")] = NameObject("/Launch")
        w.write(self.path)
        with self.assertRaisesRegex(ValueError, "active"):
            extract(self.path, self.w)

    def test_formula(self):
        for s in [
            "x²",
            "x³",
            "10⁻²",
            "ω = 40°",
            "6.5 cm/s",
            "10 m/s²",
            "0.02",
            "0.2",
            "μ = 1",
        ]:
            self.assertEqual(classify(s), "equation")
        with self.assertRaises(ValueError):
            mathml("<math><script/></math>")

    def test_path(self):
        with self.assertRaises(ValueError):
            asset(self.w, "../secret.png")
        with self.assertRaises(ValueError):
            private(Path.cwd())

    def test_fonts(self):
        with self.assertRaisesRegex(ValueError, "Missing"):
            fonts(str(self.w))

    @needs_fonts
    def test_omission(self):
        del self.d["rights"]["permission"]
        with self.assertRaisesRegex(ValueError, "authority"):
            render(self.d, self.w, self.pdf)

    def test_optional(self):
        self.d["sections"][0]["take"] = 1
        write(self.w, "document", self.d)
        report = verify(self.w, self.pdf)
        self.assertEqual(report["optional_maximum"], 2)
        self.assertTrue(report["structural_errors"])
        self.assertFalse(report["academically_verified"])

    def test_missing(self):
        self.d["blocks"][1].update(
            expected_parts=2, parts=[{"kind": "graph"}], number=4
        )
        write(self.w, "document", self.d)
        reasons = verify(self.w, self.pdf)["structural_errors"]
        self.assertIn("missing figure 1", reasons)
        self.assertIn("parts 1", reasons)
        self.assertIn("en numbering", reasons)

    @needs_fonts
    def test_batch(self):
        before = digest(self.path)
        (self.inbox / "copy.pdf").write_bytes(self.path.read_bytes())
        self.a.dry_run = True
        self.assertTrue(run(self.a)["files"][1]["duplicate"])
        self.a.dry_run = False
        with patch(
            "digitize_tool.__main__.produce", side_effect=ValueError("interrupted")
        ):
            self.assertTrue(run(self.a)["failed"])
        self.assertTrue((self.w / before / "document.json").exists())
        self.assertEqual(run(self.a)["failed"], 0)
        with patch("digitize_tool.__main__.produce", side_effect=AssertionError):
            self.assertEqual(run(self.a)["failed"], 0)
        self.assertEqual(before, digest(self.path))

    @needs_fonts
    def test_signoff(self):
        for q in self.d["blocks"]:
            q["checked"] = content_digest(q, self.w)
        self.d["blocks"][-1]["unresolved"] = True
        write(self.w, "document", self.d)
        self.assertTrue(verify(self.w, self.pdf)["critical"])
        self.d["blocks"][-1]["unresolved"] = False
        for q in self.d["blocks"]:
            q["checked"] = content_digest(q, self.w)
        write(self.w, "document", self.d)
        r = produce(self.w, self.pdf, ("en", "ml"))
        self.assertTrue(r["ready_for_review"])
        self.assertFalse(r["academically_verified"])
        self.assertTrue(
            process(self.bilingual(), self.w, None, self.pdf, "signoff")[
                "academically_verified"
            ]
        )
        with self.assertRaises(ValueError):
            process(self.bilingual(), self.w, None, self.pdf, "handoff")
        self.d["blocks"][1]["text"] = "changed"
        write(self.w, "document", self.d)
        self.assertFalse(verify(self.w, self.pdf)["academically_verified"])

    @needs_fonts
    def test_render(self):
        hashes = []
        for grade, year, subject in [
            ("plus-two", 2026, "Mathematics"),
            ("plus-one", 2019, "Physics"),
        ]:
            self.d["meta"].update(
                {
                    "class": grade,
                    "year": year,
                    "subject": subject,
                    "exam_title": "Second Terminal",
                }
            )
            report = render(self.d, self.w, self.pdf)
            hashes.append(report["fonts"])
            with fitz.open(self.pdf) as d:
                self.assertEqual(len(d), 3)
                self.assertAlmostEqual(d[0].rect.width, 595, delta=1)
                self.assertIn(subject.upper(), d[0].get_text())
                self.assertNotIn("AnanthuStudy", d[0].get_text())
                self.assertIn("Simplify", d[1].get_text())
                self.assertTrue(any("Malayalam" in f for f in report["embedded"]))
        self.assertEqual(*hashes)

    def test_review(self):
        write(self.w, "document", self.d)
        verify(self.w, self.pdf)
        issues = load(self.w, "review")
        issues[1]["corrected"] = {"text": "new"}
        write(self.w, "edits", issues)
        self.a.corrections = self.w / "edits.json"
        a = self.bilingual()
        a.corrections = self.a.corrections
        process(a, self.w, None, self.pdf, "correct")
        with self.assertRaises(ValueError):
            process(a, self.w, None, self.pdf, "correct")
        with self.assertRaisesRegex(ValueError, "requested"):
            process(self.a, self.w, None, self.pdf, "correct")

    def test_multiline_section(self):
        sec, conflict = section_rule(
            "Answer any five questions from question numbers 12 to 17. Each carries three scores. (5 x 8 = 15)"
        )
        self.assertEqual(sec, {"first": 12, "last": 17, "points": 3, "take": 5})
        self.assertTrue(conflict)

    def test_malayalam_is_independent(self):
        self.d["blocks"][-1].pop("math")
        write(self.w, "document", self.d)
        self.assertEqual(verify(self.w, self.pdf)["noncritical"], 1)

    def test_formula_tokens(self):
        self.d["blocks"][1]["text"] = "0.02 10⁻² 6.5 cm 40°"
        write(self.w, "document", self.d)
        verify(self.w, self.pdf)
        self.assertTrue(
            any(
                "⁻²" in r["tokens"] and "0.02" in r["tokens"]
                for r in load(self.w, "mathematics")["blocks"]
            )
        )
