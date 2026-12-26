"""Regression tests for the independent review findings (task 5.13)."""

import argparse
import json
import tempfile
import unittest
from pathlib import Path

import pymupdf

from .__main__ import process
from .extract import digest
from .review import content_digest, fingerprint, load, verify, write
from .sample import sample


class Findings(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.w = Path(tmp.name).resolve()
        self.pdf = self.w / "draft.pdf"
        self.d = sample(("en",))

    def run_verify(self):
        write(self.w, "document", self.d)
        return verify(self.w, self.pdf)

    def errors(self):
        return self.run_verify()["structural_errors"]

    def items(self):
        self.run_verify()
        return load(self.w, "review")

    def confirm_all(self):
        for q in self.d["blocks"]:
            q["checked"] = content_digest(q, self.w)

    # Requirement 7.4
    def test_incorrect_printed_section_equation(self):
        self.d["sections"][0]["printed"] = "(5 x 8 = 15)"
        self.assertTrue(self.errors())
        self.d["sections"][0]["printed"] = "5 x 8 = 15"
        self.assertTrue(any("printed equation is wrong" in e for e in self.errors()))

    # Requirement 7.5
    def test_parenthesized_question_score_in_two_point_section(self):
        self.d["blocks"][1]["score"] = "(3)"
        self.assertIn("score 1", self.errors())
        self.d["blocks"][1]["score"] = "(2)"
        self.assertNotIn("score 1", self.errors())

    def test_half_and_one_and_half_scores(self):
        self.d["sections"][0].update(points=1.5, take=2)
        self.d["meta"]["maximum"] = 3
        self.d["blocks"][1]["score"] = "1½"
        self.assertNotIn("score 1", self.errors())
        self.d["blocks"][1]["score"] = "2"
        self.assertIn("score 1", self.errors())
        self.d["sections"][0].update(points=0.5, take=2)
        self.d["meta"]["maximum"] = 1
        self.d["blocks"][1]["score"] = "½"
        self.assertNotIn("score 1", self.errors())

    # Requirement 7.9
    def test_optional_section_maximum_uses_take_not_count(self):
        self.d["sections"] = [{"first": 1, "last": 2, "take": 1, "points": 2}]
        self.d["meta"]["maximum"] = 4
        self.assertTrue(any("maximum score mismatch" in e for e in self.errors()))
        self.d["meta"]["maximum"] = 2
        self.assertFalse(any("maximum score mismatch" in e for e in self.errors()))

    # Requirement 8.6
    def test_checked_parent_with_pending_part(self):
        self.d["blocks"][1]["parts"] = [
            {"label": "a", "text": "Part A", "score": "2", "unresolved": True}
        ]
        self.d["blocks"][1]["score"] = "2"
        self.confirm_all()
        items = self.items()
        self.assertEqual([r["path"] for r in items], [["parts", 0]])
        self.assertEqual(items[0]["priority"], "P0")

    def test_checked_parent_with_stale_confirmed_part(self):
        part = {"label": "a", "text": "Part A", "score": "2"}
        self.d["blocks"][1]["parts"] = [part]
        self.d["blocks"][1]["score"] = "2"
        part["checked"] = content_digest(part, self.w)
        part["text"] = "Part A edited"
        self.confirm_all()
        self.assertEqual([r["path"] for r in self.items()], [["parts", 0]])

    # Requirement 8.7
    def test_stale_status_checked_does_not_clear(self):
        for q in self.d["blocks"]:
            q["status"] = "checked"
        self.assertEqual(len(self.items()), len(self.d["blocks"]))

    def test_global_cover_checked_true_does_not_clear(self):
        self.d["source"] = {"checksum": "0" * 64, "pages": 1}
        self.d["pages"] = [1]
        self.d["cover_checked"] = True
        self.confirm_all()
        self.assertTrue(any(r["index"] == -1 for r in self.items()))
        self.d["pairing_checked"] = True
        self.assertTrue(any(r["index"] == -1 for r in self.items()))

    # Requirement 8.4
    def test_or_alternative_with_different_score(self):
        q = self.d["blocks"][1]
        q["score"] = "2"
        q["alternatives"] = [{"text": "Other", "score": "3"}]
        self.assertIn("alternative score 1", self.errors())
        q["alternatives"][0]["score"] = "2"
        self.assertNotIn("alternative score 1", self.errors())

    # Requirement 8.8
    def test_signoff_and_handoff_refused_with_blockers(self):
        self.d["blocks"][1]["score"] = "(3)"
        write(self.w, "document", self.d)
        for action in ("signoff", "handoff"):
            a = argparse.Namespace(
                question_languages="en",
                lang=None,
                reviewer="Reviewer",
                inbox=self.w.parent / "inbox-private",
            )
            with self.assertRaises(ValueError):
                process(a, self.w, None, self.pdf, action)
        self.assertFalse((self.w / "signoff.json").exists())

    def test_pending_review_item_blocks_readiness(self):
        report = self.run_verify()
        self.assertTrue(report["critical"])
        self.assertFalse(report["ready_for_review"])

    # Requirement 12.6
    def test_rights_and_signoff_are_independent(self):
        self.d["meta"]["maximum"] = 4
        self.confirm_all()
        write(self.w, "document", self.d)
        doc = pymupdf.open()
        doc.new_page().insert_text((72, 72), "Draft")
        doc.save(self.pdf)
        doc.close()
        stamp = fingerprint(self.d, self.w)
        write(self.w, "typography", {"sha256": digest(self.pdf), "input": stamp})
        report = verify(self.w, self.pdf)
        if not report["rendered"] or report["structural_errors"]:
            self.skipTest("minimal PDF not accepted by M4 inspection")
        self.assertTrue(report["ready_for_review"])
        self.assertFalse(report["academically_verified"])
        # Signoff alone does not make the document ready for ingestion.
        write(
            self.w,
            "signoff",
            {"input": stamp, "output": report["output"], "reviewer": "R"},
        )
        report = verify(self.w, self.pdf)
        self.assertTrue(report["academically_verified"])
        self.assertFalse(report["ready_for_ingestion"])
        # Verified rights alone, without signoff, is not enough either.
        (self.w / "signoff.json").unlink()
        self.d["rights"].update(
            status="verified", evidence="letter", attribution="Board"
        )
        write(self.w, "document", self.d)
        write(
            self.w,
            "typography",
            {"sha256": digest(self.pdf), "input": fingerprint(self.d, self.w)},
        )
        report = verify(self.w, self.pdf)
        self.assertFalse(report["ready_for_ingestion"])
        json.dumps(report)


if __name__ == "__main__":
    unittest.main()
