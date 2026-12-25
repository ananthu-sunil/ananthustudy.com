import json
import tempfile
import unittest
from pathlib import Path

import cv2
import numpy as np

from .figures import attach, overlaps, place
from .render import block
from .review import verify, write
from .sample import sample
from .tables import collect, detect


def grid(im, x, y, widths, heights, skip=()):
    """Draw a ruled table; ``skip`` lists (x0, x1, y) interior segments to omit."""
    xs = [x]
    for w in widths:
        xs.append(xs[-1] + w)
    ys = [y]
    for h in heights:
        ys.append(ys[-1] + h)
    for yy in ys:
        cv2.line(im, (xs[0], yy), (xs[-1], yy), 0, 3)
    for xx in xs:
        cv2.line(im, (xx, ys[0]), (xx, ys[-1]), 0, 3)
    for a, b, yy in skip:
        cv2.line(im, (a, yy), (b, yy), 255, 7)
    return xs, ys


def page_image():
    return np.full((1100, 800), 255, np.uint8)


def line(text, x0, y0, x1, y1, w=800, h=1100):
    return {"text": text, "bbox": [x0 / w, y0 / h, x1 / w, y1 / h]}


class Tables(unittest.TestCase):
    def test_regular_grid_reconstructed_with_cell_text(self):
        im = page_image()
        xs, ys = grid(im, 100, 300, [200, 200, 200], [80, 80, 80])
        lines = [
            line(f"r{r}c{c}", xs[c] + 20, ys[r] + 20, xs[c] + 120, ys[r] + 60)
            for r in range(3)
            for c in range(3)
        ]
        found = detect(im, lines)
        self.assertEqual(len(found), 1)
        t = found[0]
        self.assertTrue(t["unresolved"])
        self.assertEqual([len(r) for r in t["table"]], [3, 3, 3])
        self.assertEqual(t["table"][1], ["r1c0", "r1c1", "r1c2"])
        self.assertEqual([len(r) for r in t["cells"]], [3, 3, 3])

    def test_merged_cell_makes_row_counts_differ(self):
        im = page_image()
        grid(im, 100, 300, [200, 200, 200], [80, 80, 80], skip=[(310, 590, 460)])
        # Remove the vertical rules inside the middle row's merged span.
        for x in (300, 500):
            cv2.line(im, (x, 385), (x, 455), 255, 7)
        self.assertEqual(detect(im, []), [])

    def test_misaligned_columns_rejected(self):
        im = page_image()
        grid(im, 100, 300, [300, 300], [80, 80, 80])
        # Second row split at a different x than the others.
        cv2.line(im, (250, 380), (250, 460), 0, 3)
        cv2.line(im, (430, 460), (430, 540), 0, 3)
        self.assertEqual(detect(im, []), [])

    def test_single_row_or_single_column_rejected(self):
        im = page_image()
        grid(im, 100, 300, [200, 200, 200], [80])
        grid(im, 100, 600, [300], [80, 80, 80])
        self.assertEqual(detect(im, []), [])

    def test_collect_assigns_question_and_flags_p0(self):
        im = page_image()
        grid(im, 100, 300, [200, 200], [80, 80])
        kept = [
            {"page": 1, "bbox": [0.1, 0.9, 0.5, 0.95], "question": 3},
            {"page": 2, "bbox": [0.1, 0.1, 0.5, 0.15], "question": 4},
        ]
        page, flags = {"lines": []}, []
        collect(page, im, 2, kept, lambda b, k: f"assets/{k}.png", flags)
        self.assertEqual(page["tables"][0]["question"], 4)
        self.assertEqual(flags[0]["priority"], "P0")
        # With no earlier question on this page the open question carries over.
        page = {"lines": []}
        collect(page, im, 2, kept[:1], lambda b, k: f"assets/{k}.png", [])
        self.assertEqual(page["tables"][0]["question"], 3)


class Overlap(unittest.TestCase):
    def test_overlaps(self):
        self.assertTrue(overlaps([0.1, 0.1, 0.5, 0.5], [[0.05, 0.05, 0.6, 0.6]]))
        self.assertTrue(overlaps([0.2, 0.2, 0.3, 0.3], [[0.1, 0.1, 0.9, 0.9]]))
        self.assertFalse(overlaps([0.1, 0.1, 0.3, 0.3], [[0.5, 0.5, 0.9, 0.9]]))
        self.assertFalse(overlaps([0.1, 0.1, 0.3, 0.3], [[0.29, 0.29, 0.9, 0.9]]))

    def test_ruled_table_is_not_also_a_figure(self):
        im = page_image()
        grid(im, 100, 300, [200, 200, 200], [80, 80, 80])
        page = {"lines": [], "split": 0, "body": True}
        page["tables"] = detect(im, [])
        kept = [{"page": 2, "bbox": [0.1, 0.1, 0.5, 0.15], "question": 1}]
        with tempfile.TemporaryDirectory() as t:
            place(
                im,
                2,
                page,
                kept,
                {},
                [],
                ("en",),
                [],
                {"flags": []},
                Path(t),
                lambda *a: "assets/x.png",
            )
        self.assertEqual(page.get("figures", []), [])

    def test_irregular_grid_stays_a_figure_for_review(self):
        im = page_image()
        grid(im, 100, 300, [300, 300], [80, 80, 80])
        cv2.line(im, (250, 380), (250, 460), 0, 3)  # misaligned column rule
        page = {"lines": [], "split": 0, "body": True}
        page["tables"] = detect(im, [])
        self.assertEqual(page["tables"], [])
        kept = [{"page": 2, "bbox": [0.1, 0.1, 0.5, 0.15], "question": 1}]
        doc = {"flags": []}
        with tempfile.TemporaryDirectory() as t:
            place(
                im,
                2,
                page,
                kept,
                {},
                [],
                ("en",),
                [],
                doc,
                Path(t),
                lambda *a: "assets/x.png",
            )
        self.assertEqual(len(page["figures"]), 1)


class Attach(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.w = Path(tmp.name).resolve()
        (self.w / "assets").mkdir()
        for name in ("fig", "tab"):
            cv2.imwrite(str(self.w / "assets" / f"{name}.png"), page_image()[:60, :80])
        self.doc = sample(("en",))
        self.doc["pages"] = [
            {
                "figures": [
                    {
                        "question": 1,
                        "bbox": [0.1, 0.2, 0.4, 0.4],
                        "asset": "assets/fig.png",
                    },
                    {
                        "question": None,
                        "bbox": [0.1, 0.5, 0.4, 0.6],
                        "asset": "assets/fig.png",
                    },
                    {
                        "question": 9,
                        "bbox": [0.1, 0.7, 0.4, 0.8],
                        "asset": "assets/fig.png",
                    },
                ],
                "tables": [
                    {
                        "question": 2,
                        "bbox": [0.1, 0.5, 0.9, 0.7],
                        "asset": "assets/tab.png",
                        "table": [["a", "b"], ["1", "2"]],
                    }
                ],
            }
        ]
        self.doc["flags"] = []

    def test_items_attach_to_their_question_blocks(self):
        attach(self.doc, ("en",))
        q1, q2 = [b for b in self.doc["blocks"] if b["kind"] == "question"]
        self.assertEqual([f["asset"] for f in q1["figures"]], ["assets/fig.png"])
        self.assertNotIn("tables", q1)
        table = q2["tables"][0]
        self.assertEqual(table["table"], [["a", "b"], ["1", "2"]])
        self.assertTrue(table["unresolved"])
        self.assertEqual(table["kind"], "table")
        reasons = [f["reason"] for f in self.doc["flags"]]
        self.assertEqual(len(reasons), 1)
        self.assertIn("question 9", reasons[0])

    def test_renderer_places_figure_and_table_in_block(self):
        attach(self.doc, ("en",))
        q1, q2 = [b for b in self.doc["blocks"] if b["kind"] == "question"]
        self.assertIn("<img", block(q1, self.w))
        html = block(q2, self.w)
        self.assertIn("<table>", html)
        self.assertIn("<td>1</td>", html)

    def test_verifier_sees_table_node_as_p0_and_checks_rows(self):
        attach(self.doc, ("en",))
        write(self.w, "document", self.doc)
        verify(self.w, self.w / "none.pdf")
        items = [
            i
            for i in json.loads((self.w / "review.json").read_text("utf8"))
            if i.get("path", [])[-2:] == ["tables", 0]
        ]
        self.assertEqual([i["priority"] for i in items], ["P0"])
        # Ragged rows are a structural table error.
        self.doc["blocks"][2]["tables"][0]["table"] = [["a", "b"], ["1"]]
        write(self.w, "document", self.doc)
        self.assertIn(
            "table 2", verify(self.w, self.w / "none.pdf")["structural_errors"]
        )


if __name__ == "__main__":
    unittest.main()
