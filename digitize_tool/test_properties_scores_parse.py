"""Property tests for score parsing."""

import unittest
from fractions import Fraction

from hypothesis import given, settings
from hypothesis import strategies as st

from digitize_tool import scores

HALF = "\u00bd"


@st.composite
def score_cases(draw):
    n = draw(st.integers(min_value=0, max_value=20))
    h = draw(st.integers(min_value=0, max_value=1))
    body = f"{n}{HALF}" if h and n else (HALF if h else str(n))
    forms = [f"({body})", f"[{body}]", body]
    if h:
        forms.append(f"{n}{HALF}" if n else HALF)
    # Split n into a + b; the half (if any) rides on the second addend.
    a = draw(st.integers(min_value=0, max_value=n))
    b = n - a
    second = f"{b}{HALF}" if h and b else (HALF if h else str(b))
    forms.append(f"({a} + {second})")
    forms.append(f"{a} + {second}")
    return n, h, draw(st.sampled_from(forms))


class ScoreParsingProperties(unittest.TestCase):
    # Feature: m41-exam-digitization, Property 6
    # Property 6: Score parsing matches a reference model
    # **Validates: Requirements 7.1**
    @settings(max_examples=200, deadline=None, derandomize=True)
    @given(score_cases())
    def test_parse_matches_reference_model(self, case):
        n, h, text = case
        self.assertEqual(scores.parse(text), Fraction(2 * n + h, 2), text)


if __name__ == "__main__":
    unittest.main()
