"""Property tests for the canonical expression form."""

import unittest

from hypothesis import HealthCheck, given, settings
from hypothesis import strategies as st

from digitize_tool import mathexpr
from digitize_tool.math_strategies import trees


class CanonicalInjectivity(unittest.TestCase):
    # Feature: m41-exam-digitization, Property 2
    # Property 2: Canonical form is injective
    # **Validates: Requirements 5.3, 5.4**
    @settings(
        max_examples=200,
        deadline=None,
        derandomize=True,
        suppress_health_check=[HealthCheck.too_slow, HealthCheck.filter_too_much],
    )
    @given(trees(), trees())
    def test_canonical_equal_iff_trees_equal(self, a, b):
        self.assertEqual(mathexpr.canonical(a) == mathexpr.canonical(b), a == b)

    # Feature: m41-exam-digitization, Property 2
    # **Validates: Requirements 5.3, 5.4**
    @settings(
        max_examples=200,
        deadline=None,
        derandomize=True,
        suppress_health_check=[HealthCheck.too_slow, HealthCheck.filter_too_much],
    )
    @given(st.data())
    def test_equal_and_unequal_pairs(self, data):
        a = data.draw(trees())
        b = data.draw(st.one_of(st.just(a), trees(max_leaves=3)))
        self.assertEqual(mathexpr.canonical(a) == mathexpr.canonical(b), a == b)


if __name__ == "__main__":
    unittest.main()
