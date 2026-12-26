"""Property tests: grouping preserves source text."""

import unittest

from hypothesis import given, settings
from hypothesis import strategies as st

from digitize_tool.structure import group

# Feature: m41-exam-digitization, Property 15: Grouping preserves source text
# **Validates: Requirements 9.1, 9.2, 4.7**

WORD = st.text(alphabet="abcdefghijklmnopqrstuvwxyz", min_size=2, max_size=8)
LINE = st.lists(WORD, min_size=1, max_size=6).map(" ".join)


@st.composite
def question(draw):
    number = draw(st.integers(min_value=1, max_value=99))
    start = draw(LINE)
    rest = draw(st.lists(LINE, max_size=5))
    texts = [start, *rest]
    two_pages = draw(st.booleans())
    split = draw(st.integers(min_value=0, max_value=len(rest))) if two_pages else None
    score = draw(st.one_of(st.none(), st.integers(min_value=1, max_value=9)))
    return number, texts, split, score


class GroupingPreservesText(unittest.TestCase):
    @settings(max_examples=100, deadline=None)
    @given(question())
    def test_text_pages_and_score(self, case):
        number, texts, split, score = case
        lines, pages = [], []
        for i, t in enumerate(texts):
            page = 2 if split is not None and i > split else 1
            pages.append(page)
            printed = f"{number}. {t}" if i == 0 else t
            if score is not None and i == len(texts) - 1:
                printed += f" ({score})"
            lines.append(
                {
                    "text": printed,
                    "page": page,
                    "bbox": [0.1, 0.1, 0.9, 0.12],
                    "lang": "en",
                    "kind": "line",
                    "confidence": 0.9,
                }
            )
        blocks = group(lines)
        self.assertEqual(len(blocks), 1)
        q = blocks[0]
        self.assertEqual(q["kind"], "question")
        self.assertEqual(q["number"], number)
        self.assertEqual(q["text"], " ".join(texts))
        self.assertEqual(q["pages"], sorted(set(pages)))
        if score is None:
            self.assertNotIn("score", q)
        else:
            self.assertEqual(q["score"], f"({score})")


if __name__ == "__main__":
    unittest.main()
