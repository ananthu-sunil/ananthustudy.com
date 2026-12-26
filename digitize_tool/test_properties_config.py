"""Property tests for language-mode configuration."""

import unittest

from hypothesis import given, settings
from hypothesis import strategies as st

from digitize_tool import config


class LanguageModeProperties(unittest.TestCase):
    # Feature: m41-exam-digitization, Property 18
    # Property 18: Invalid language modes are rejected
    # **Validates: Requirements 1.3**
    @settings(max_examples=200, deadline=None, derandomize=True)
    @given(
        st.one_of(
            st.text(),
            st.integers(),
            st.binary(),
            st.lists(st.text(max_size=3), max_size=3),
            st.sampled_from(
                [
                    "EN",
                    "ml",
                    "ml,en",
                    "en, ml",
                    " en",
                    "en,",
                    "en,ml,",
                    "en,en",
                    "eng",
                    "",
                ]
            ),
        ).filter(lambda v: not (isinstance(v, str) and v in config.VALID_MODES))
    )
    def test_invalid_modes_rejected(self, value):
        with self.assertRaises(ValueError) as cm:
            config.parse_languages(value)
        message = str(cm.exception)
        for valid in config.VALID_MODES:
            self.assertIn(valid, message)

    def test_valid_modes_accepted(self):
        self.assertEqual(config.parse_languages(None), ("en",))
        self.assertEqual(config.parse_languages("en"), ("en",))
        self.assertEqual(config.parse_languages("en,ml"), ("en", "ml"))


if __name__ == "__main__":
    unittest.main()
