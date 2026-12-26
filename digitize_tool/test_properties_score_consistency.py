"""Property tests: question and part scores agree with section points."""

import tempfile
import unittest
from pathlib import Path

from hypothesis import given, settings
from hypothesis import strategies as st

from digitize_tool.review import verify, write
from digitize_tool.sample import sample

HALF = "\u00bd"

# Scores in half-point steps, kept as Fractions with a printed form.
halves = st.integers(min_value=1, max_value=16)


def printed(h2):
    """Print h2 half-points in one of the supported formats."""
    whole, half = divmod(h2, 2)
    body = f"{whole}{HALF}" if half and whole else (HALF if half else str(whole))
    return f"({body})" if h2 % 3 else f"[{body}]"


class ScoreConsistencyProperties(unittest.TestCase):
    # Feature: m41-exam-digitization, Property 8
    # Property 8: Question and part score consistency
    # **Validates: Requirements 7.5, 7.6**
    @settings(max_examples=150, deadline=None, derandomize=True)
    @given(
        halves,
        halves,
        st.one_of(st.none(), st.lists(halves, min_size=1, max_size=4)),
        st.booleans(),
    )
    def test_question_and_part_score_errors(self, points, own, parts, match_parts):
        if parts is not None and match_parts and own >= len(parts):
            # Force the parts to sum to the question score.
            parts = [1] * (len(parts) - 1) + [own - (len(parts) - 1)]
        with tempfile.TemporaryDirectory() as tmp:
            w = Path(tmp)
            d = sample(("en",))
            d["languages"] = ["en"]
            d["instructions"] = {"en": d["instructions"]["en"]}
            sec_points = points / 2 if points % 2 else points // 2
            d["sections"] = [{"first": 1, "last": 2, "take": 2, "points": sec_points}]
            d["meta"]["maximum"] = 2 * sec_points
            q = d["blocks"][1]
            q["score"] = printed(own)
            if parts is not None:
                q["parts"] = [
                    {
                        "kind": "part",
                        "label": chr(97 + i),
                        "text": "x",
                        "score": printed(s),
                    }
                    for i, s in enumerate(parts)
                ]
            write(w, "document", d)
            errors = verify(w, w / "draft.pdf")["structural_errors"]
            self.assertEqual("score 1" in errors, own != points, errors)
            expect_part = parts is not None and sum(parts) != own
            self.assertEqual("part score 1" in errors, expect_part, errors)


if __name__ == "__main__":
    unittest.main()
