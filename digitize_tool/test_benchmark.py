import json
import tempfile
import unittest
from pathlib import Path

from .benchmark import benchmark
from .review import write
from .sample import sample


class BenchmarkTests(unittest.TestCase):
    def test_report_shape_and_source_checksums(self):
        with tempfile.TemporaryDirectory() as t:
            w = Path(t) / "w"
            w.mkdir()
            doc = sample(["en"])
            write(w, "extraction", doc)
            write(w, "document", doc)
            src = Path(t) / "source.pdf"
            src.write_bytes(b"%PDF-1.4 stand-in")
            r = benchmark(w, 2, "4", [src])
            saved = json.loads((w / "benchmark.json").read_text("utf8"))
            self.assertEqual(r["automatic"]["questions_detected"], 2)
            self.assertTrue(saved["automatic"]["questions_match_expected"])
            self.assertTrue(saved["assisted"]["maximum_matches_expected"])
            self.assertEqual(saved["automatic"]["missing_question_numbers"], [])
            self.assertEqual(saved["automatic"]["unassigned_figures"], 0)
            self.assertEqual(
                set(saved["automatic"]["review_items"]), {"P0", "P1", "P2"}
            )
            self.assertTrue(saved["sources"]["unchanged"])
            self.assertEqual(saved["sources"]["before"], saved["sources"]["after"])
            self.assertEqual(saved["expected"], {"questions": 2, "maximum": 4})


if __name__ == "__main__":
    unittest.main()
