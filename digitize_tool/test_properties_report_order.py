"""Property tests: review report ordering."""

import re
import unittest

from hypothesis import given, settings
from hypothesis import strategies as st

from digitize_tool.report import html

# Feature: m41-exam-digitization, Property 17: Review report ordering
# **Validates: Requirements 16.3**

RANK = {"P0": 0, "P1": 1, "P2": 2}

ITEM = st.fixed_dictionaries(
    {
        "priority": st.sampled_from(["P0", "P1", "P2"]),
        "page": st.integers(min_value=1, max_value=20),
        "question": st.integers(min_value=1, max_value=99),
        "reason": st.text(max_size=10),
        "value": st.text(max_size=10),
    }
)


class ReportOrdering(unittest.TestCase):
    @settings(max_examples=100, deadline=None)
    @given(st.lists(ITEM, max_size=30))
    def test_priority_non_decreasing(self, items):
        out = html(items, {"question_languages": ["en"]}, None)
        shown = re.findall(r'<article class="(P[0-2])">', out)
        self.assertEqual(len(shown), len(items))
        ranks = [RANK[p] for p in shown]
        self.assertEqual(ranks, sorted(ranks))
        self.assertEqual(sorted(shown), sorted(i["priority"] for i in items))


if __name__ == "__main__":
    unittest.main()
