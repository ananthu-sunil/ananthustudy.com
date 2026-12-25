"""Property tests for the maximum attainable score."""

import tempfile
import unittest
from fractions import Fraction
from pathlib import Path

from hypothesis import given, settings
from hypothesis import strategies as st

from digitize_tool import scores
from digitize_tool.review import verify, write
from digitize_tool.sample import sample

points = st.one_of(
    st.integers(min_value=1, max_value=10),
    st.integers(min_value=0, max_value=9).map(lambda n: n + 0.5),
)


@st.composite
def section_lists(draw):
    """Contiguous sections, each with 1 <= take <= question count."""
    sections = []
    first = 1
    for _ in range(draw(st.integers(min_value=1, max_value=5))):
        count = draw(st.integers(min_value=1, max_value=12))
        take = draw(st.integers(min_value=1, max_value=count))
        sections.append(
            {
                "first": first,
                "last": first + count - 1,
                "take": take,
                "points": draw(points),
            }
        )
        first += count
    return sections


def reference(sections):
    return sum(
        (Fraction(s["take"]) * Fraction(s["points"]) for s in sections), Fraction(0)
    )


def mismatch_reported(sections, stated, question_score):
    with tempfile.TemporaryDirectory() as tmp:
        w = Path(tmp)
        d = sample(("en",))
        d["languages"] = ["en"]
        d["instructions"] = {"en": d["instructions"]["en"]}
        d["sections"] = sections
        d["meta"]["maximum"] = stated
        # Printed question scores must not influence the computed maximum.
        d["blocks"][1]["score"] = question_score
        write(w, "document", d)
        report = verify(w, w / "draft.pdf")
        return any(
            e.startswith("maximum score mismatch") for e in report["structural_errors"]
        )


class MaximumProperties(unittest.TestCase):
    # Feature: m41-exam-digitization, Property 9
    # Property 9: Maximum attainable reference model
    # **Validates: Requirements 7.7, 7.8, 7.9**
    @settings(max_examples=100, deadline=None, derandomize=True)
    @given(section_lists())
    def test_maximum_matches_reference_model(self, sections):
        self.assertEqual(scores.maximum(sections), reference(sections))

    # Feature: m41-exam-digitization, Property 9
    # **Validates: Requirements 7.8, 7.9**
    @settings(max_examples=100, deadline=None, derandomize=True)
    @given(
        section_lists(),
        st.integers(min_value=-3, max_value=3),
        st.sampled_from(["(1)", "(2)", "(3)", "[4]", "1 + 2", "\u00bd"]),
    )
    def test_mismatch_reported_iff_sum_differs(self, sections, delta, question_score):
        total = reference(sections)
        stated = float(total) + delta if total.denominator != 1 else int(total) + delta
        expected = Fraction(str(stated)) != total
        self.assertEqual(mismatch_reported(sections, stated, question_score), expected)


if __name__ == "__main__":
    unittest.main()
