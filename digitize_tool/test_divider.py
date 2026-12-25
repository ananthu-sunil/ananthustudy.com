import unittest

import numpy as np

from .extract import broken_divider


def page(dash_gap=0):
    """Synthetic 1200x1700 page: two text-like columns and a vertical rule."""
    im = np.full((1700, 1200), 255, np.uint8)
    for y in range(300, 1500, 40):
        im[y : y + 12, 100:480] = 0
        im[y : y + 12, 720:1100] = 0
    top = 300
    while top < 1000:
        end = min(top + 150, 1000)
        im[top:end, 598:601] = 0
        top = end + dash_gap
    return im


class BrokenDivider(unittest.TestCase):
    def test_dashed_rule_is_found(self):
        x = broken_divider(page(dash_gap=6))
        self.assertTrue(590 <= x <= 610)

    def test_plain_text_columns_have_no_divider(self):
        im = page()
        im[:, 595:605] = 255
        self.assertEqual(broken_divider(im), 0)


class FigureArtifacts(unittest.TestCase):
    def test_edge_header_and_rule_components_are_rejected(self):
        from .figures import scan_artifact

        w, h = 1000, 1400
        self.assertTrue(scan_artifact(0, 0, 150, 200, w, h))  # page-edge shadow
        self.assertTrue(scan_artifact(150, 20, 300, 40, w, h))  # header band
        self.assertTrue(scan_artifact(500, 300, 12, 1000, w, h))  # divider rule
        self.assertFalse(scan_artifact(200, 400, 400, 300, w, h))  # real diagram
