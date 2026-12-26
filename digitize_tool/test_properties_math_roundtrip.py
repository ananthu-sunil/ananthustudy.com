"""Property tests for the expression round trip."""

import unittest

from hypothesis import given, settings

from digitize_tool import mathexpr
from digitize_tool.math_strategies import legal_trees, trees


class ExpressionRoundTripProperties(unittest.TestCase):
    # Feature: m41-exam-digitization, Property 1
    # Property 1: Expression round trip
    # **Validates: Requirements 5.1, 5.10**
    @settings(max_examples=200, deadline=None, derandomize=True)
    @given(trees())
    def test_canonical_round_trip_wide(self, t):
        # Canonical form accepts any string, including XML-illegal characters.
        self.assertEqual(mathexpr.from_canonical(mathexpr.canonical(t)), t)

    # Feature: m41-exam-digitization, Property 1
    # **Validates: Requirements 5.1, 5.10**
    @settings(max_examples=200, deadline=None, derandomize=True)
    @given(legal_trees())
    def test_round_trip(self, t):
        c = mathexpr.canonical(t)
        self.assertEqual(mathexpr.from_canonical(c), t)
        parsed = mathexpr.parse_mathml(mathexpr.to_mathml(t))
        self.assertEqual(mathexpr.canonical(parsed), c)


if __name__ == "__main__":
    unittest.main()
