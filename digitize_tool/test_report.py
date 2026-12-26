import re
import tempfile
import unittest
from pathlib import Path

from . import report


def item(priority, question, **extra):
    return {
        "question": question,
        "page": 1,
        "priority": priority,
        "reason": "r",
        "value": "v",
        **extra,
    }


class ReportTests(unittest.TestCase):
    def test_orders_by_priority(self):
        review = [item("P2", 3), item("P0", 2), item("P1", 1), item("P0", 1)]
        out = report.html(review, {"question_languages": ["en"]}, None)
        found = re.findall(r"<article class=\"(P\d)\"", out)
        self.assertEqual(found, ["P0", "P0", "P1", "P2"])

    def test_escapes_and_is_inert(self):
        bad = "<script>alert(1)</script>&\"'"
        review = [item("P0", bad, value=bad, candidate=bad, reason=bad)]
        out = report.html(review, {}, None)
        self.assertNotIn("<script", out)
        self.assertNotIn(bad, out)
        self.assertIn("&lt;script&gt;", out)
        self.assertIn("Content-Security-Policy", out)

    def test_math_sanitized_and_crop_embedded(self):
        with tempfile.TemporaryDirectory() as tmp:
            w = Path(tmp)
            (w / "assets").mkdir()
            png = bytes.fromhex("89504e470d0a1a0a0000000d49484452") + (
                (2).to_bytes(4) + (2).to_bytes(4)
            )
            (w / "assets" / "c.png").write_bytes(png)
            node = {"text": "x", "math": "<math><mi>x</mi></math>"}
            ok = item("P0", 1, value=node, crop="assets/c.png")
            bad = item("P0", 2, value={"math": "<math><script/></math>"})
            out = report.html([ok, bad], {}, w)
            self.assertIn("data:image/png;base64,", out)
            self.assertIn("<math><mi>x</mi></math>", out)
            self.assertNotIn("<script", out)

    def test_unsafe_crop_not_embedded(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = report.html([item("P0", 1, crop="../x.png")], {}, Path(tmp))
            self.assertNotIn("data:image", out)

    def test_malayalam_items_hidden_in_en_mode(self):
        ml = item("P1", 1, value={"lang": "ml", "text": "x"})
        self.assertNotIn(
            "<article", report.html([ml], {"question_languages": ["en"]}, None)
        )
        self.assertIn(
            "<article", report.html([ml], {"question_languages": ["en", "ml"]}, None)
        )


if __name__ == "__main__":
    unittest.main()
