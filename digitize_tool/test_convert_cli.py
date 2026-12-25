"""End-to-end tests of `convert`, `benchmark`, batch resume and unsafe paths through main()."""

import contextlib
import hashlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import fitz

from . import __main__ as cli
from .__main__ import main
from .review import load, write
from .testenv import needs_fonts

SUMMARY_FIELDS = {
    "source",
    "subject",
    "class",
    "examination",
    "year",
    "source_pages",
    "generated_pages",
    "questions",
    "maximum_attainable",
    "math_review",
    "uncertain_figures",
    "structural_errors",
    "manual_review",
    "output",
    "status",
    "render_error",
    "input_quality",
}


def build(path):
    with fitz.open() as d:
        pages = [
            [(100, "General instructions " * 3)],
            [
                (
                    80,
                    "Answer any 2 questions from 1 to 2. Each carries 2 score (2 x 2 = 4)",
                ),
                (100, "1. Name the device that converts light into electric"),
                (115, "current and state the principle it uses (2)"),
                (170, "2. Explain the working of a simple pendulum in detail"),
                (185, "and give its period for small oscillations here. (2)"),
            ],
        ]
        for items in pages:
            page = d.new_page()
            for y, text in items:
                page.insert_text((50, y), text, fontsize=11)
        d.save(path)


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


class Base(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name).resolve()
        self.src = self.base / "src"
        self.src.mkdir()
        self.pdf = self.src / "paper.pdf"
        build(self.pdf)
        self.w = self.base / "work"
        self.before = sha(self.pdf)

    def cli(self, *args):
        out, err = io.StringIO(), io.StringIO()
        with (
            mock.patch.object(sys, "argv", ["digitize", *map(str, args)]),
            contextlib.redirect_stdout(out),
            contextlib.redirect_stderr(err),
        ):
            code = main()
        return code, out.getvalue(), err.getvalue()

    def convert(self, *extra):
        return self.cli("convert", "--input", self.pdf, "--work", self.w, *extra)


class Convert(Base):
    @needs_fonts
    def test_json_summary_fields_exit_zero_and_no_signoff(self):
        code, out, _ = self.convert("--json")
        self.assertEqual(code, 0)
        summary = json.loads(out)
        self.assertEqual(set(summary), SUMMARY_FIELDS)
        self.assertEqual(summary["source"], "paper.pdf")
        self.assertEqual(summary["questions"], 2)
        self.assertIsNone(summary["render_error"])
        self.assertTrue(Path(summary["output"]).is_file())
        self.assertGreaterEqual(summary["generated_pages"], 1)
        self.assertFalse((self.w / "signoff.json").exists())
        self.assertTrue((self.w / "review.html").is_file())
        self.assertEqual(sha(self.pdf), self.before)

    @needs_fonts
    def test_text_summary_lines(self):
        code, out, _ = self.convert()
        self.assertEqual(code, 0)
        lines = dict(line.split(": ", 1) for line in out.strip().splitlines())
        self.assertEqual(set(lines), SUMMARY_FIELDS)
        self.assertEqual(lines["source"], "paper.pdf")
        self.assertEqual(lines["questions"], "2")
        self.assertFalse((self.w / "signoff.json").exists())

    def test_render_failure_still_writes_reports_and_exits_two(self):
        with mock.patch.object(cli, "render", side_effect=RuntimeError("boom")):
            code, out, _ = self.convert("--json")
        self.assertEqual(code, 2)
        summary = json.loads(out)
        self.assertEqual(summary["failed"], 1)
        self.assertIn("boom", summary["render_error"])
        self.assertIsNone(summary["output"])
        self.assertIsNone(summary["generated_pages"])
        self.assertTrue((self.w / "review.html").is_file())
        self.assertTrue((self.w / "review.json").is_file())
        self.assertFalse((self.w / "signoff.json").exists())
        self.assertEqual(sha(self.pdf), self.before)

    @needs_fonts
    def test_rerun_keeps_corrections(self):
        self.assertEqual(self.convert("--json")[0], 0)
        extraction = (self.w / "extraction.json").read_bytes()
        doc = load(self.w, "document")
        q = next(b for b in doc["blocks"] if b["kind"] == "question")
        q["text"] = "Corrected by a human reviewer."
        write(self.w, "document", doc)
        self.assertEqual(self.convert("--json")[0], 0)
        again = load(self.w, "document")
        q2 = next(b for b in again["blocks"] if b["kind"] == "question")
        self.assertEqual(q2["text"], "Corrected by a human reviewer.")
        self.assertEqual((self.w / "extraction.json").read_bytes(), extraction)
        self.assertFalse((self.w / "signoff.json").exists())

    @needs_fonts
    def test_different_source_in_same_workspace_refused(self):
        self.assertEqual(self.convert("--json")[0], 0)
        other = self.src / "other.pdf"
        with fitz.open() as d:
            d.new_page().insert_text((50, 100), "1. Something else entirely (1)")
            d.save(other)
        code, _, err = self.cli("convert", "--input", other, "--work", self.w)
        self.assertEqual(code, 2)
        self.assertIn("new workspace", json.loads(err)["error"])


class Benchmark(Base):
    @needs_fonts
    def test_benchmark_end_to_end(self):
        self.assertEqual(self.convert("--json")[0], 0)
        code, out, _ = self.cli(
            "benchmark",
            "--work",
            self.w,
            "--input",
            self.pdf,
            "--expect-questions",
            2,
            "--expect-maximum",
            "4",
        )
        self.assertEqual(code, 0)
        report = json.loads(out)
        saved = json.loads((self.w / "benchmark.json").read_text("utf8"))
        self.assertEqual(report["expected"], saved["expected"])
        self.assertEqual(saved["expected"], {"questions": 2, "maximum": 4})
        for mode in ("automatic", "assisted"):
            self.assertEqual(saved[mode]["questions_detected"], 2)
            self.assertTrue(saved[mode]["questions_match_expected"])
            self.assertIn("maximum_matches_expected", saved[mode])
            self.assertEqual(set(saved[mode]["review_items"]), {"P0", "P1", "P2"})
        self.assertTrue(saved["sources"]["unchanged"])
        self.assertEqual(saved["sources"]["before"], {"paper.pdf": self.before})
        self.assertEqual(sha(self.pdf), self.before)

    def test_benchmark_without_workspace_fails_with_exit_two(self):
        code, _, err = self.cli("benchmark", "--work", self.base / "none")
        self.assertEqual(code, 2)
        self.assertIn("error", json.loads(err))

    @needs_fonts
    def test_benchmark_input_must_be_a_file(self):
        self.assertEqual(self.convert("--json")[0], 0)
        code, _, err = self.cli("benchmark", "--work", self.w, "--input", self.src)
        self.assertEqual(code, 2)
        self.assertIn("source PDF", json.loads(err)["error"])


class UnsafePaths(Base):
    def error(self, *args):
        code, _, err = self.cli(*args)
        self.assertEqual(code, 2)
        return json.loads(err)["error"]

    def test_output_inside_source_directory_refused(self):
        msg = self.error(
            "convert",
            "--input",
            self.src,
            "--work",
            self.w,
            "--output",
            self.src / "o.pdf",
        )
        self.assertTrue(msg)

    def test_output_equal_to_source_refused(self):
        self.error(
            "convert", "--input", self.pdf, "--work", self.w, "--output", self.pdf
        )
        self.assertEqual(sha(self.pdf), self.before)

    def test_work_overlapping_source_refused(self):
        self.assertIn(
            "Separate", self.error("convert", "--input", self.pdf, "--work", self.src)
        )

    def test_work_inside_repository_refused(self):
        self.assertIn(
            "outside the checkout",
            self.error(
                "convert",
                "--input",
                self.pdf,
                "--work",
                cli.ROOT / ".digitize-test-work",
            ),
        )

    def test_unrelated_existing_output_not_overwritten(self):
        target = self.base / "mine.pdf"
        target.write_bytes(b"precious")
        code, out, _ = self.convert("--json", "--output", target)
        # Render error is captured into the summary, and the file stays intact.
        self.assertEqual(code, 2)
        self.assertIn("unrelated", json.loads(out)["render_error"])
        self.assertEqual(target.read_bytes(), b"precious")

    def test_non_pdf_output_refused(self):
        code, out, _ = self.convert("--json", "--output", self.base / "out.txt")
        self.assertEqual(code, 2)
        self.assertIn("PDF", json.loads(out)["render_error"])

    def test_missing_input_refused(self):
        self.error("convert", "--input", self.base / "missing.pdf", "--work", self.w)


class BatchResume(Base):
    @needs_fonts
    def test_rerun_skips_finished_and_continues_after_failure(self):
        second = self.src / "second.pdf"
        with fitz.open() as d:
            d.new_page().insert_text((50, 100), "1. Another paper question (1)")
            d.save(second)
        real = cli.render
        calls = []

        def flaky(doc, w, out):
            calls.append(1)
            if len(calls) == 2:
                raise RuntimeError("interrupted")
            return real(doc, w, out)

        args = (
            "batch",
            "--input",
            self.src,
            "--work",
            self.w,
            "--output",
            self.base / "d",
        )
        with mock.patch.object(cli, "render", side_effect=flaky):
            code, out, _ = self.cli(*args)
        first = json.loads(out)
        self.assertEqual(code, 2)
        self.assertEqual(first["failed"], 1)
        done = [r for r in first["files"] if "error" not in r]
        self.assertEqual(len(done), 1)
        pdfs = {p.name: p.stat().st_mtime_ns for p in (self.base / "d").glob("*.pdf")}
        self.assertEqual(len(pdfs), 1)

        with mock.patch.object(cli, "render", side_effect=real) as spy:
            code, out, _ = self.cli(*args)
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(out)["failed"], 0)
        self.assertEqual(
            spy.call_count, 1
        )  # only the failed document is rendered again
        after = {p.name: p.stat().st_mtime_ns for p in (self.base / "d").glob("*.pdf")}
        self.assertEqual(len(after), 2)
        for name, stamp in pdfs.items():
            self.assertEqual(after[name], stamp)
        self.assertEqual(sha(self.pdf), self.before)


if __name__ == "__main__":
    unittest.main()
