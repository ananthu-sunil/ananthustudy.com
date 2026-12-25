import tempfile
import unittest
from pathlib import Path

import cv2
import numpy as np

from .figures import detect, place


def drawing(im, x, y):
    """A borderless line drawing: circle with a diameter and a tangent."""
    cv2.circle(im, (x + 80, y + 80), 70, 0, 3)
    cv2.line(im, (x, y + 80), (x + 160, y + 80), 0, 3)
    cv2.line(im, (x + 80, y + 150), (x + 200, y + 190), 0, 3)


def crop(im, box, w, name):
    return f"assets/{name}.png"


def page_with(im, lines):
    return {"lines": lines, "split": 0, "body": True}


class Figures(unittest.TestCase):
    def test_unbordered_figure_found_and_text_ignored(self):
        im = np.full((1100, 800), 255, np.uint8)
        cv2.putText(im, "3. Find x", (50, 100), cv2.FONT_HERSHEY_SIMPLEX, 1, 0, 2)
        drawing(im, 300, 400)
        text = [[50 / 800, 60 / 1100, 200 / 800, 120 / 1100]]
        found = detect(im, text)
        self.assertEqual(len(found), 1)
        x0, y0, x1, _ = found[0]
        self.assertLess(x0, 320 / 800)
        self.assertGreater(y0, 380 / 1100)
        self.assertGreater(x1, 480 / 800)

    def test_blank_page_and_specks_give_nothing(self):
        im = np.full((1100, 800), 255, np.uint8)
        im[500:504, 300:304] = 0
        self.assertEqual(detect(im, []), [])

    def run_place(self, im, kept, **page):
        doc = {"flags": []}
        pg = {"lines": [], "split": 0, "body": True, **page}
        with tempfile.TemporaryDirectory() as t:
            place(im, 2, pg, kept, {}, [], ("en",), [], doc, Path(t), crop)
        return pg, doc

    def test_associates_with_nearest_preceding_question(self):
        im = np.full((1100, 800), 255, np.uint8)
        drawing(im, 300, 600)
        kept = [
            {"page": 2, "bbox": [0.1, 0.1, 0.5, 0.15], "question": 4},
            {"page": 2, "bbox": [0.1, 0.3, 0.5, 0.35], "question": 5},
            {"page": 2, "bbox": [0.1, 0.9, 0.5, 0.95], "question": 6},
        ]
        pg, doc = self.run_place(im, kept)
        self.assertEqual([f["question"] for f in pg["figures"]], [5])
        self.assertFalse([f for f in doc["flags"] if "P0" in str(f)])

    def test_carries_question_from_previous_page(self):
        im = np.full((1100, 800), 255, np.uint8)
        drawing(im, 300, 100)
        kept = [{"page": 1, "bbox": [0.1, 0.9, 0.5, 0.95], "question": 7}]
        pg, _ = self.run_place(im, kept)
        self.assertEqual(pg["figures"][0]["question"], 7)

    def test_unassigned_figure_is_p0(self):
        im = np.full((1100, 800), 255, np.uint8)
        drawing(im, 300, 100)
        pg, doc = self.run_place(im, [])
        self.assertIsNone(pg["figures"][0]["question"])
        self.assertTrue(
            any(isinstance(f, dict) and f["priority"] == "P0" for f in doc["flags"])
        )

    def test_duplicate_across_columns_kept_once(self):
        im = np.full((1100, 800), 255, np.uint8)
        drawing(im, 60, 400)
        drawing(im, 460, 400)
        kept = [{"page": 2, "bbox": [0.1, 0.1, 0.5, 0.15], "question": 2}]
        pg, _ = self.run_place(im, kept, split=0.5)
        self.assertEqual(len(pg["figures"]), 1)

    def test_figure_in_malayalam_region_takes_region_numeral(self):
        im = np.full((1100, 800), 255, np.uint8)
        drawing(im, 560, 400)
        doc = {"flags": []}
        pg = {"lines": [], "split": 0.5, "body": True}
        kept = [{"page": 2, "bbox": [0.1, 0.1, 0.4, 0.15], "question": 9}]
        with tempfile.TemporaryDirectory() as t:
            place(
                im,
                2,
                pg,
                kept,
                {(2, 1): "ml"},
                [(2, 1, 0.1, 3)],
                ("en",),
                [],
                doc,
                Path(t),
                crop,
            )
        self.assertEqual(pg["figures"][0]["question"], 3)


if __name__ == "__main__":
    unittest.main()
