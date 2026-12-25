"""Tests for the `correct` action: nested paths, digests and confirmation."""

import tempfile
import unittest
from copy import deepcopy
from pathlib import Path

from hypothesis import given, settings
from hypothesis import strategies as st

from .review import apply_corrections, content_digest, load, verify, write
from .sample import sample
from .test_review_digest import nested


class Correct(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.w = Path(tmp.name).resolve()
        self.d = sample(("en",))
        self.d["blocks"].append(nested())
        self.i = len(self.d["blocks"]) - 1
        self.key = self.d["source"].get("checksum", "synthetic")

    def item(self, path, **extra):
        node = self.d["blocks"][self.i]
        for step in path:
            node = node[step]
        return {
            "id": self.key,
            "index": self.i,
            "path": path,
            "digest": content_digest(node, self.w),
            "value": deepcopy(node),
            "corrected": None,
            "confirm": False,
            **extra,
        }

    def apply(self, *items):
        return apply_corrections(self.d, list(items), self.w)

    def test_nested_path_patch(self):
        n = self.apply(self.item(["parts", 0, "parts", 0], corrected={"text": "New"}))
        self.assertEqual(n, 1)
        self.assertEqual(
            self.d["blocks"][self.i]["parts"][0]["parts"][0]["text"], "New"
        )

    def test_confirm_sets_current_digest_after_patch(self):
        path = ["parts", 0]
        self.apply(self.item(path, corrected={"text": "Find y."}, confirm=True))
        node = self.d["blocks"][self.i]["parts"][0]
        self.assertEqual(node["checked"], content_digest(node, self.w))

    def test_confirm_requires_digest(self):
        it = self.item([], confirm=True)
        del it["digest"]
        with self.assertRaises(ValueError):
            self.apply(it)
        self.assertNotIn("checked", self.d["blocks"][self.i])

    def test_stale_digest_refused(self):
        it = self.item([], confirm=True)
        it["digest"] = "0" * 64
        with self.assertRaises(ValueError):
            self.apply(it)
        self.assertNotIn("checked", self.d["blocks"][self.i])

    def test_stale_value_refused_after_edit(self):
        it = self.item(["parts", 0])
        self.d["blocks"][self.i]["parts"][0]["text"] = "edited elsewhere"
        it["corrected"] = {"text": "x"}
        with self.assertRaises(ValueError):
            self.apply(it)

    def test_bad_path_refused(self):
        for path in (["parts", 5], ["nope"], ["parts", True], "parts"):
            it = self.item([], confirm=True)
            it["path"] = path
            with self.assertRaises(ValueError):
                self.apply(it)

    def test_patch_cannot_set_checked_or_status(self):
        for patch in ({"checked": "x"}, {"status": "checked"}):
            with self.assertRaises(ValueError):
                self.apply(self.item([], corrected=patch))

    def test_edit_without_confirm_drops_prior_confirmation(self):
        q = self.d["blocks"][self.i]
        q["checked"] = content_digest(q, self.w)
        self.apply(self.item([], corrected={"text": "changed"}))
        self.assertNotIn("checked", q)

    def test_confirmation_is_invalidated_by_later_edit(self):
        self.apply(self.item(["parts", 0], confirm=True))
        q = self.d["blocks"][self.i]
        q["parts"][0]["text"] = "changed later"
        self.assertNotEqual(
            q["parts"][0]["checked"], content_digest(q["parts"][0], self.w)
        )

    def test_no_auto_approval_without_confirm(self):
        self.apply(self.item([], corrected={"text": "changed"}))
        self.assertNotIn("checked", self.d["blocks"][self.i])
        write(self.w, "document", self.d)
        verify(self.w, self.w / "draft.pdf")
        self.assertTrue(
            any(
                r["index"] == self.i and r["path"] == [] for r in load(self.w, "review")
            )
        )

    def test_confirmed_item_leaves_review(self):
        for k in range(len(self.d["blocks"])):
            q = self.d["blocks"][k]
            q["checked"] = content_digest(q, self.w)
        self.apply(self.item([], corrected={"text": "Answer again."}, confirm=True))
        write(self.w, "document", self.d)
        verify(self.w, self.w / "draft.pdf")
        self.assertEqual(load(self.w, "review"), [])

    def test_invalid_batch_changes_nothing_on_disk_contract(self):
        good = self.item([], corrected={"text": "ok"})
        bad = self.item(["parts", 0])
        bad["digest"] = "bad"
        bad["corrected"] = {"text": "x"}
        with self.assertRaises(ValueError):
            self.apply(good, bad)

    def test_duplicate_target_refused(self):
        a = self.item([], corrected={"text": "one"})
        with self.assertRaises(ValueError):
            self.apply(a, deepcopy(a))


class ConfirmProperty(unittest.TestCase):
    @settings(max_examples=50, deadline=None, derandomize=True)
    @given(st.text(min_size=1, max_size=20), st.text(min_size=1, max_size=20))
    def test_confirm_checked_equals_digest(self, old, new):
        """Confirmation stores the digest of the content after the patch."""
        w = Path(".")
        doc = sample(("en",))
        q = doc["blocks"][0]
        q["text"] = old
        item = {
            "id": doc["source"].get("checksum", "synthetic"),
            "index": 0,
            "path": [],
            "digest": content_digest(q, w),
            "value": deepcopy(q),
            "corrected": {"text": new},
            "confirm": True,
        }
        apply_corrections(doc, [item], w)
        self.assertEqual(doc["blocks"][0]["text"], new)
        self.assertEqual(
            doc["blocks"][0]["checked"], content_digest(doc["blocks"][0], w)
        )


if __name__ == "__main__":
    unittest.main()
