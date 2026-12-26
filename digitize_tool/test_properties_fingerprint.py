"""Property tests for fingerprint sensitivity."""

import copy
import unittest
from pathlib import Path
from unittest import mock

from hypothesis import given, settings
from hypothesis import strategies as st

from digitize_tool import review

W = Path("unused-workspace")
TEXT = st.text(min_size=0, max_size=12)
FIELDS = ["text", "math", "candidate", "title", "score", "page"]


@st.composite
def documents(draw):
    blocks = [
        {
            "id": f"q{i}",
            "text": draw(TEXT),
            "score": draw(st.integers(0, 10)),
            "page": draw(st.integers(1, 20)),
            "parts": [{"text": draw(TEXT)} for _ in range(draw(st.integers(0, 2)))],
        }
        for i in range(draw(st.integers(1, 4)))
    ]
    return {
        "blocks": blocks,
        "rights": {"status": draw(TEXT)},
        "question_languages": draw(st.sampled_from(["en", "en,ml"])),
        "source": {"title": draw(TEXT)},
    }


def leaves(obj, path=()):
    """Yield paths to every string or int leaf under blocks and source."""
    if isinstance(obj, dict):
        for k, v in obj.items():
            yield from leaves(v, path + (k,))
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            yield from leaves(v, path + (i,))
    elif isinstance(obj, (str, int)) and not isinstance(obj, bool):
        yield path


def changed(value):
    return value + 1 if isinstance(value, int) else value + "x"


class FingerprintProperties(unittest.TestCase):
    # Feature: m41-exam-digitization, Property 13
    # Property 13: Fingerprint sensitivity
    # **Validates: Requirements 1.7, 17.6**
    @settings(max_examples=200, deadline=None, derandomize=True)
    @given(documents(), st.data())
    def test_academic_field_change_changes_fingerprint(self, doc, data):
        base = review.fingerprint(doc, W)
        self.assertEqual(base, review.fingerprint(copy.deepcopy(doc), W))
        paths = [p for p in leaves({"blocks": doc["blocks"], "source": doc["source"]})]
        path = data.draw(st.sampled_from(paths))
        other = copy.deepcopy(doc)
        node = other
        for key in path[:-1]:
            node = node[key]
        node[path[-1]] = changed(node[path[-1]])
        self.assertNotEqual(base, review.fingerprint(other, W))

    # Feature: m41-exam-digitization, Property 13
    # **Validates: Requirements 1.7, 17.6**
    @settings(max_examples=100, deadline=None, derandomize=True)
    @given(documents())
    def test_language_mode_change_changes_fingerprint(self, doc):
        other = copy.deepcopy(doc)
        other["question_languages"] = (
            "en" if doc["question_languages"] == "en,ml" else "en,ml"
        )
        self.assertNotEqual(review.fingerprint(doc, W), review.fingerprint(other, W))

    # Feature: m41-exam-digitization, Property 13
    # **Validates: Requirements 1.7, 17.6**
    @settings(max_examples=100, deadline=None, derandomize=True)
    @given(documents(), st.text(min_size=1, max_size=8))
    def test_template_version_change_changes_fingerprint(self, doc, suffix):
        base = review.fingerprint(doc, W)
        bumped = dict(review.MASTER, version=review.MASTER["version"] + suffix)
        with mock.patch.object(review, "MASTER", bumped):
            self.assertNotEqual(base, review.fingerprint(doc, W))


if __name__ == "__main__":
    unittest.main()
