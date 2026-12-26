import unittest

from .structure import group


def lines(*items):
    out = []
    for i, item in enumerate(items):
        text, page, *kind = item if isinstance(item, tuple) else (item, 1)
        out.append(
            {
                "text": text,
                "page": page,
                "bbox": [0.1, 0.1 + i / 100, 0.9, 0.12 + i / 100],
                "lang": "en",
                "kind": kind[0] if kind else "line",
                "confidence": 0.9,
            }
        )
    return out


class GroupTests(unittest.TestCase):
    def test_multiline_question_and_trailing_score(self):
        b = group(lines("3. Define the unit of", "electric current. (2)", "4. Next"))
        self.assertEqual([x["number"] for x in b], [3, 4])
        self.assertEqual(b[0]["text"], "Define the unit of electric current.")
        self.assertEqual(b[0]["score"], "(2)")
        self.assertNotIn("score", b[1])

    def test_cross_page_continuation_records_pages(self):
        b = group(lines(("5. A body moves", 1), ("with speed v. (3)", 2)))
        self.assertEqual(b[0]["pages"], [1, 2])
        self.assertEqual(b[0]["text"], "A body moves with speed v.")

    def test_section_collects_instruction_lines(self):
        b = group(
            lines(
                ("Answer any 6 questions", 1, "section"),
                "from 1 to 7. Each carries 1 score.",
                "1. First",
            )
        )
        self.assertEqual([x["kind"] for x in b], ["section", "question"])
        self.assertIn("Each carries", b[0]["text"])

    def test_parts_with_scores_and_roman_nesting(self):
        b = group(
            lines(
                "8. Consider the circuit.",
                "(a) Name the law. (1)",
                "(b) Explain:",
                "(i) first case (1)",
                "(ii) second case (1)",
                "(c) Calculate. (2)",
            )
        )
        q = b[0]
        self.assertEqual([p["label"] for p in q["parts"]], ["a", "b", "c"])
        self.assertEqual(len(q["parts"][1]["parts"]), 2)
        self.assertEqual(q["parts"][0]["score"], "(1)")
        self.assertEqual(q["expected_parts"], 3)

    def test_options_and_skipped_letter_expectation(self):
        b = group(lines("2. Pick one.", "(A) one", "(B) two", "(D) four"))
        q = b[0]
        self.assertEqual([o["label"] for o in q["options"]], ["A", "B", "D"])
        self.assertEqual(q["expected_options"], 4)
        c = group(lines("2. Pick one.", "(a) one", "(b) two", "(c) three", "(d) four"))
        self.assertEqual(len(c[0]["options"]), 4)
        self.assertNotIn("parts", c[0])

    def test_or_alternative_same_number_and_unnumbered(self):
        b = group(lines("9. Option one (3)", "OR", "9. Option two (3)"))
        self.assertEqual(len(b), 1)
        self.assertEqual(b[0]["alternatives"][0]["text"], "Option two")
        self.assertEqual(b[0]["alternatives"][0]["score"], "(3)")
        c = group(lines("9. Option one", "OR", "Option two (2)", "10. Next"))
        self.assertEqual(c[0]["alternatives"][0]["text"], "Option two")
        self.assertEqual(c[1]["number"], 10)

    def test_marks_dropped_and_no_generated_text(self):
        src = lines("1. Find 1.5 kg of x", ("hsslive.in", 1, "mark"))
        b = group(src)
        self.assertEqual(b[0]["text"], "Find 1.5 kg of x")
        self.assertEqual(b[0]["evidence"][0]["line"], 0)

    def test_misread_roman_label_is_not_a_new_question(self):
        b = group(lines("22. a) Which relation holds?", "1) a = 0.7 x", "23. Next"))
        self.assertEqual([x["number"] for x in b], [22, 23])
        self.assertIn(
            "1) a = 0.7 x",
            " ".join([b[0]["text"], *(p["text"] for p in b[0].get("parts", []))]),
        )

    def test_unsupported_trailing_bracket_stays_in_text(self):
        b = group(lines("1. Use the set (a, b)"))
        self.assertEqual(b[0]["text"], "Use the set (a, b)")
        self.assertNotIn("score", b[0])


if __name__ == "__main__":
    unittest.main()
