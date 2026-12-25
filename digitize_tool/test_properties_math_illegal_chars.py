"""Tests for XML-illegal characters in mathematical expressions."""

import tempfile
import unittest
from pathlib import Path

from hypothesis import given, settings
from hypothesis import strategies as st

from digitize_tool import mathexpr
from digitize_tool.math_strategies import legal_text
from digitize_tool.review import load, sanitize_findings, verify, write
from digitize_tool.sample import sample

ILLEGAL_CHARS = [chr(c) for c in range(0x20) if chr(c) not in "\t\n\r"] + [
    "\ud800",
    "\udfff",
    "\ufffe",
    "\uffff",
]
illegal_char = st.sampled_from(ILLEGAL_CHARS)
# Any string, with illegal characters likely present.
mixed_text = st.text(
    st.one_of(
        illegal_char,
        st.characters(codec="utf-8"),
        st.sampled_from("0123456789+-=()/ x"),
    ),
    max_size=20,
)
# Strings for the parse_text properties, built so some expression remains.
math_text = st.builds(
    lambda a, b, c: a + b + c,
    st.text(alphabet="0123456789+-=()/x^ ", max_size=8),
    st.text(alphabet=st.one_of(illegal_char, st.just("1")), max_size=4),
    st.text(alphabet="0123456789+-=()/x^ ", max_size=8),
)


def leaf_values(t):
    if t[0] in mathexpr.LEAVES:
        yield t[1]
    for c in t[2]:
        yield from leaf_values(c)


class IllegalCharacterProperties(unittest.TestCase):
    # Feature: m41-exam-digitization, Property 1 (input contract)
    # **Validates: Requirements 5.1, 5.10**
    @settings(max_examples=100, deadline=None, derandomize=True)
    @given(
        st.sampled_from(mathexpr.LEAVES),
        legal_text(),
        illegal_char,
        legal_text(),
    )
    def test_to_mathml_rejects_illegal(self, kind, a, bad, b):
        t = ("row", "", (("num", "1", ()), (kind, a + bad + b, ())))
        with self.assertRaises(ValueError) as cm:
            mathexpr.to_mathml(t)
        self.assertIn(f"U+{ord(bad):04X}", str(cm.exception))
        self.assertIn("<" + kind + ">", str(cm.exception))

    # **Validates: Requirements 5.1, 5.10**
    @settings(max_examples=200, deadline=None, derandomize=True)
    @given(mixed_text)
    def test_sanitize_removes_exactly_illegal(self, s):
        expected = "".join(c for c in s if c not in ILLEGAL_CHARS)
        self.assertEqual(mathexpr.sanitize(s), expected)
        self.assertEqual(
            [c for _, c in mathexpr.xml_illegal(s)],
            [c for c in s if c in ILLEGAL_CHARS],
        )
        self.assertEqual(mathexpr.xml_illegal(mathexpr.sanitize(s)), [])

    # **Validates: Requirements 5.1, 5.10**
    @settings(max_examples=200, deadline=None, derandomize=True)
    @given(math_text)
    def test_parse_text_output_is_xml_legal(self, s):
        try:
            t = mathexpr.parse_text(s)
        except ValueError:
            return  # empty expression
        for v in leaf_values(t):
            self.assertEqual(mathexpr.xml_illegal(v), [])
        self.assertEqual(
            mathexpr.canonical(mathexpr.parse_mathml(mathexpr.to_mathml(t))),
            mathexpr.canonical(t),
        )


class IllegalCharacterExamples(unittest.TestCase):
    def test_regression_counterexample(self):
        t = ("td", "", (("row", "", (("num", "0", ()), ("text", "\x1f", ()))),))
        with self.assertRaisesRegex(ValueError, r"<text>.*U\+001F"):
            mathexpr.to_mathml(t)
        # Canonical form still round-trips.
        self.assertEqual(mathexpr.from_canonical(mathexpr.canonical(t)), t)
        with self.assertRaises(ValueError):
            mathexpr.parse_mathml("<math><mtext>\x1f</mtext></math>")

    def test_carriage_return_survives_round_trip(self):
        t = ("text", "a\rb", ())
        self.assertEqual(mathexpr.parse_mathml(mathexpr.to_mathml(t)), t)

    def test_parse_text_drops_and_keeps_input(self):
        raw = "2+\x1f3"
        self.assertEqual(mathexpr.parse_text(raw), mathexpr.parse_text("2+3"))
        self.assertEqual(raw, "2+\x1f3")
        self.assertEqual(mathexpr.xml_illegal(raw), [(2, "\x1f")])


class IllegalCharacterVerify(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.w = Path(tmp.name)
        self.pdf = self.w / "draft.pdf"
        self.d = sample()

    def test_review_item_and_raw_evidence_preserved(self):
        block = self.d["blocks"][1]
        block["text"] = "Find 2+3 now"
        block["candidate"] = "Find 2+\x1f3 now"
        write(self.w, "document", self.d)
        verify(self.w, self.pdf)
        items = [r for r in load(self.w, "review") if r.get("removed")]
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0]["priority"], "P0")
        self.assertEqual(items[0]["path"], [])
        self.assertEqual(items[0]["removed"][0]["code_point"], "U+001F")
        self.assertIn("U+001F", items[0]["reason"])
        self.assertIn("candidate", items[0]["reason"])
        saved = load(self.w, "document")["blocks"][1]
        self.assertEqual(saved["candidate"], "Find 2+\x1f3 now")

    def test_illegal_char_in_prose_only_is_not_flagged(self):
        block = self.d["blocks"][1]
        block["text"] = "Write the answer"
        block.pop("math")
        block["candidate"] = "Write\x1f the answer"
        self.assertEqual(sanitize_findings(block), [])

    def test_math_field_reports_whole_evidence(self):
        n = {"math": "<math><mn>1</mn></math>", "math_evidence": "1\x0b"}
        found = sanitize_findings(n)
        self.assertEqual(found[0][2], "math_evidence")
        self.assertEqual(found[0][3], [(1, "\x0b")])


if __name__ == "__main__":
    unittest.main()
