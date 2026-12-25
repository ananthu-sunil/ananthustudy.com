import unittest

import cv2
import numpy as np

from .extract import clean_number, latin_noise_columns, latin_noise_page, reread_section

ENGLISH = [
    {
        "text": "What is the time period of a second pendulum in the lab",
        "confidence": 0.8,
    },
    {
        "text": "If the energy of an orbiting satellite is negative of its",
        "confidence": 0.75,
    },
]
NOISE = [
    {"text": "ofemd wrlymoaj qwoxn bnmtkl zxcvb pqrstu", "confidence": 0.3},
    {"text": "hgfdsa lkjhgf mnbvcx poiuyt rewqas dfghjk", "confidence": 0.3},
]


class LatinNoiseColumns(unittest.TestCase):
    def test_noise_column_beside_clear_english_is_flagged(self):
        self.assertEqual(latin_noise_columns({0: ENGLISH, 1: NOISE}), {1})
        self.assertEqual(latin_noise_columns({0: NOISE, 1: ENGLISH}), {0})

    def test_poor_english_scan_without_clear_sibling_is_kept(self):
        self.assertEqual(latin_noise_columns({0: NOISE, 1: NOISE}), set())

    def test_two_english_columns_are_kept(self):
        self.assertEqual(latin_noise_columns({0: ENGLISH, 1: ENGLISH}), set())

    def test_short_column_is_not_judged(self):
        self.assertEqual(latin_noise_columns({0: ENGLISH, 1: NOISE[:0]}), set())


class LatinNoisePage(unittest.TestCase):
    def test_single_column_noise_page_is_flagged(self):
        self.assertTrue(latin_noise_page(NOISE))

    def test_english_page_is_kept(self):
        self.assertFalse(latin_noise_page(ENGLISH))

    def test_short_page_is_not_judged(self):
        self.assertFalse(latin_noise_page(NOISE[:1]))


class CleanNumber(unittest.TestCase):
    def test_noise_before_number_is_dropped(self):
        self.assertEqual(clean_number("\ufffd3. Find the mass"), "3. Find the mass")
        self.assertEqual(clean_number("; 1. Find the mass"), "1. Find the mass")

    def test_comma_after_number_reads_as_period(self):
        self.assertEqual(clean_number("19, (a) The pressure"), "19. (a) The pressure")
        self.assertEqual(clean_number("13, Match the columns"), "13. Match the columns")

    def test_other_text_is_unchanged(self):
        for text in ("10, 20 and 30 are even", "(a) velocity", "The value 5, is small"):
            self.assertEqual(clean_number(text), text)


class RereadSection(unittest.TestCase):
    def test_heading_line_is_read_again(self):
        im = np.full((200, 1400), 255, np.uint8)
        text = "Answer any 5 questions from 8 to 14. Each carries 2 scores."
        cv2.putText(im, text, (20, 110), cv2.FONT_HERSHEY_SIMPLEX, 1.4, 0, 3)
        sec, _ = reread_section(im, [0.0, 0.25, 1.0, 0.75])
        self.assertEqual(sec, {"first": 8, "last": 14, "points": 2, "take": 5})

    def test_blank_line_does_not_parse(self):
        im = np.full((200, 1400), 255, np.uint8)
        self.assertEqual(reread_section(im, [0.0, 0.25, 1.0, 0.75]), (None, True))


if __name__ == "__main__":
    unittest.main()
