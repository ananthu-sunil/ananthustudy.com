"""Property tests: missing and duplicate question numbering."""

import tempfile
import unittest
from collections import Counter
from pathlib import Path

from hypothesis import given, settings
from hypothesis import strategies as st

from digitize_tool.review import load, verify, write
from digitize_tool.sample import sample


@st.composite
def numbering(draw):
    n = draw(st.integers(min_value=1, max_value=12))
    nums = draw(st.lists(st.integers(min_value=1, max_value=n), max_size=2 * n))
    return n, nums


def listed(errors, label):
    """Numbers reported after ``label`` in the structural errors."""
    prefix = f"en {label}: "
    found = [e[len(prefix) :] for e in errors if e.startswith(prefix)]
    assert len(found) <= 1
    return {int(x) for x in found[0].split(", ")} if found else set()


class NumberingProperties(unittest.TestCase):
    # Feature: m41-exam-digitization, Property 10
    # Property 10: Missing and duplicate numbering
    # **Validates: Requirements 4.6, 8.1**
    @settings(max_examples=100, deadline=None, derandomize=True)
    @given(numbering())
    def test_missing_and_duplicate_numbers_are_exact(self, case):
        n, nums = case
        with tempfile.TemporaryDirectory() as tmp:
            w = Path(tmp)
            d = sample(("en",))
            d["languages"] = ["en"]
            d["instructions"] = {"en": d["instructions"]["en"]}
            d["sections"] = [{"first": 1, "last": n, "take": n, "points": 1}]
            d["meta"]["maximum"] = n
            head = d["blocks"][0]
            head.pop("score", None)
            proto = d["blocks"][1]
            proto.pop("math", None)
            d["blocks"] = [head] + [
                {**proto, "number": k, "text": f"Question {k} part {i}"}
                for i, k in enumerate(nums)
            ]
            write(w, "document", d)
            report = verify(w, w / "draft.pdf")
            errors = report["structural_errors"]
            count = Counter(nums)
            self.assertEqual(
                listed(errors, "missing questions"),
                {k for k in range(1, n + 1) if k not in count},
            )
            self.assertEqual(
                listed(errors, "duplicate questions"),
                {k for k, c in count.items() if c > 1},
            )
            self.assertEqual(listed(errors, "questions outside sections"), set())
            if set(count) != set(range(1, n + 1)) or max(count.values(), default=0) > 1:
                self.assertFalse(report["ready_for_review"])
                self.assertIn("en numbering", errors)
            self.assertEqual(load(w, "academic")["structural_errors"], errors)


if __name__ == "__main__":
    unittest.main()
