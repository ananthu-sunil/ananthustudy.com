"""Property tests for printed score equation arithmetic."""

import unittest

from hypothesis import given, settings
from hypothesis import strategies as st

from digitize_tool import scores


class EquationProperties(unittest.TestCase):
    # Feature: m41-exam-digitization, Property 7
    # Property 7: Printed equation arithmetic
    # **Validates: Requirements 7.3, 7.4**
    @settings(max_examples=200, deadline=None, derandomize=True)
    @given(
        st.integers(1, 1000),
        st.integers(1, 1000),
        st.integers(1, 1_000_000),
        st.sampled_from(["\u00d7", "x", "X"]),
        st.booleans(),
    )
    def test_equation_arithmetic(self, t, p, c, sep, correct):
        if correct:
            c = t * p
        parsed = scores.equation(f"{t} {sep} {p} = {c}")
        self.assertEqual(parsed, (t, p, c))
        self.assertEqual(scores.check_equation(*parsed), t * p == c)


if __name__ == "__main__":
    unittest.main()
