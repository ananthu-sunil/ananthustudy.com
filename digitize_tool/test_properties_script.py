"""Property test for script classification."""

import string
import unittest

from hypothesis import given, settings
from hypothesis import strategies as st

from .extract import script

LATIN = st.sampled_from(string.ascii_letters)
MALAYALAM = st.characters(min_codepoint=0x0D05, max_codepoint=0x0D39)
OTHER = st.sampled_from(list(string.digits + " =+-*/^()<>.,%:;√π°²³×÷±−→"))


def shuffled(letters, others):
    return st.permutations(letters + others).map("".join)


@st.composite
def english(draw):
    letters = draw(st.lists(LATIN, min_size=4, max_size=30))
    others = draw(st.lists(OTHER, max_size=30))
    return draw(shuffled(letters, others))


@st.composite
def malayalam(draw):
    ml = draw(st.lists(MALAYALAM, min_size=4, max_size=30))
    # Fewer Latin letters than half the Malayalam count.
    latin = draw(st.lists(LATIN, max_size=(len(ml) - 1) // 2))
    others = draw(st.lists(OTHER, max_size=30))
    return draw(shuffled(ml + latin, others))


# Feature: m41-exam-digitization, Property 14: Script classification
class ScriptClassification(unittest.TestCase):
    """**Validates: Requirements 4.1**"""

    @settings(max_examples=200, deadline=None)
    @given(english())
    def test_latin_text_is_en(self, text):
        self.assertEqual(script(text), "en")

    @settings(max_examples=200, deadline=None)
    @given(malayalam())
    def test_malayalam_text_is_ml(self, text):
        self.assertEqual(script(text), "ml")

    @settings(max_examples=100, deadline=None)
    @given(st.one_of(english(), malayalam(), st.text(max_size=40)))
    def test_result_depends_only_on_string(self, text):
        self.assertEqual(script(text), script("".join(text)))
        self.assertIn(script(text), {"en", "ml", "neutral"})


if __name__ == "__main__":
    unittest.main()
