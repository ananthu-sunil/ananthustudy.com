"""Regression tests for content-bound, recursive review confirmations."""

import tempfile
import unittest
from copy import deepcopy
from pathlib import Path

from .review import content_digest, load, verify, write
from .sample import sample


def nested():
    return {
        "kind": "question",
        "lang": "en",
        "number": 2,
        "text": "Answer the parts.",
        "score": "2",
        "parts": [
            {
                "label": "a",
                "text": "Find x.",
                "score": "1",
                "options": [{"text": "1"}, {"text": "2"}],
                "parts": [{"label": "i", "text": "Deep part", "score": "1"}],
            }
        ],
        "alternatives": [{"text": "Alternative", "score": "2"}],
    }


class ContentBound(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.w = Path(tmp.name).resolve()
        self.pdf = self.w / "draft.pdf"
        self.d = sample(("en",))
        self.d["blocks"].append(nested())

    def confirm_all(self):
        for q in self.d["blocks"]:
            q["checked"] = content_digest(q, self.w)

    def review(self):
        write(self.w, "document", self.d)
        verify(self.w, self.pdf)
        return load(self.w, "review")

    def test_confirmed_document_has_no_items(self):
        self.confirm_all()
        self.assertEqual(self.review(), [])

    def test_unconfirmed_and_legacy_status_do_not_clear(self):
        for q in self.d["blocks"]:
            q["status"] = "checked"
        self.assertEqual(len(self.review()), len(self.d["blocks"]))

    def test_any_content_edit_invalidates_confirmation(self):
        edits = [
            lambda q: q.update(text="changed"),
            lambda q: q.update(score="3"),
            lambda q: q["parts"][0].update(text="Find y."),
            lambda q: q["parts"][0]["parts"][0].update(score="2"),
            lambda q: q["parts"][0]["options"][1].update(text="3"),
            lambda q: q["alternatives"][0].update(score="3"),
            lambda q: q.update(candidate="x"),
            lambda q: q.update(math_evidence="<math><mn>1</mn></math>"),
            lambda q: q["parts"][0].update(figure_ref="assets/a.png"),
        ]
        for edit in edits:
            with self.subTest(edit=edit):
                self.d["blocks"][-1] = nested()
                self.confirm_all()
                self.assertEqual(self.review(), [])
                edit(self.d["blocks"][-1])
                items = self.review()
                self.assertEqual(
                    [r["index"] for r in items], [len(self.d["blocks"]) - 1]
                )
                self.assertEqual(items[0]["path"], [])
                self.assertEqual(
                    items[0]["digest"], content_digest(self.d["blocks"][-1], self.w)
                )

    def test_asset_bytes_bind_confirmation(self):
        (self.w / "assets").mkdir()
        png = self.w / "assets" / "fig.png"
        png.write_bytes(b"one")
        block = {"kind": "figure", "lang": "en", "asset": "assets/fig.png"}
        before = content_digest(block, self.w)
        png.write_bytes(b"two")
        self.assertNotEqual(before, content_digest(block, self.w))

    def test_digest_ignores_checked_but_not_nested_content(self):
        q = nested()
        base = content_digest(q, self.w)
        q["parts"][0]["checked"] = "anything"
        self.assertEqual(base, content_digest(q, self.w))
        q["parts"][0]["parts"][0]["text"] = "edited"
        self.assertNotEqual(base, content_digest(q, self.w))

    def test_nested_unresolved_survives_confirmed_parent(self):
        self.d["blocks"][-1]["parts"][0]["parts"][0]["unresolved"] = True
        self.confirm_all()
        items = self.review()
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0]["path"], ["parts", 0, "parts", 0])
        self.assertEqual(items[0]["priority"], "P0")
        write(self.w, "document", self.d)
        report = verify(self.w, self.pdf)
        self.assertFalse(report["ready_for_review"])
        self.assertTrue(report["critical"])

    def test_nested_unresolved_not_cleared_by_own_confirmation(self):
        part = self.d["blocks"][-1]["parts"][0]["parts"][0]
        part["unresolved"] = True
        part["checked"] = content_digest(part, self.w)
        self.confirm_all()
        self.assertEqual(len(self.review()), 1)

    def test_stale_nested_confirmation_is_reported(self):
        part = self.d["blocks"][-1]["parts"][0]
        part["checked"] = content_digest(part, self.w)
        part["text"] = "Find z."
        self.confirm_all()
        items = self.review()
        self.assertEqual([r["path"] for r in items], [["parts", 0]])

    def test_stale_cover_and_pairing_flags_do_not_clear(self):
        d = deepcopy(self.d)
        d["source"] = {"checksum": "0" * 64, "pages": 1}
        d["pages"] = [1]
        d["cover_checked"] = True
        write(self.w, "document", d)
        verify(self.w, self.pdf)
        self.assertTrue(any(r["index"] == -1 for r in load(self.w, "review")))
        d["cover_checked"] = content_digest(d["meta"], self.w)
        write(self.w, "document", d)
        verify(self.w, self.pdf)
        self.assertFalse(any(r["index"] == -1 for r in load(self.w, "review")))
        d["meta"]["duration"] = "45 Minutes"
        write(self.w, "document", d)
        verify(self.w, self.pdf)
        self.assertTrue(any(r["index"] == -1 for r in load(self.w, "review")))

    def test_never_approves_academically(self):
        self.confirm_all()
        write(self.w, "document", self.d)
        self.assertFalse(verify(self.w, self.pdf)["academically_verified"])


if __name__ == "__main__":
    unittest.main()
