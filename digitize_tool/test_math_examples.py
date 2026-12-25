"""Example tests for mathematical distinctions and equivalences."""

import unittest

from digitize_tool import mathexpr

MU = "\u00b5"
MINUS = "\u2212"

# The ten pairs the Math_Validator must keep distinct (Requirement 5.4).
PAIRS = [
    ("x + y", "x - y"),
    ("10\u00b2", "10\u207b\u00b2"),
    ("0.02", "0.2"),
    ("a/b + c", "a/(b + c)"),
    ("v\u00b2", "v\u2082"),
    ("m/s", "m/s\u00b2"),
    (MU, "m"),
    ("\u03b8", "0"),
    ("2\u03c0r", "\u03c0r\u00b2"),
    ("F = ma", "F = m/a"),
]


def _mathml(body):
    return "<math>" + body + "</math>"


def _mi(s):
    return "<mi>" + s + "</mi>"


def _mn(s):
    return "<mn>" + s + "</mn>"


def _mo(s):
    return "<mo>" + s + "</mo>"


def _row(*parts):
    return "<mrow>" + "".join(parts) + "</mrow>"


# Text paired with MathML written by hand (independent of to_mathml).
EQUIVALENT = {
    "fraction": ("a/b", _mathml("<mfrac>" + _mi("a") + _mi("b") + "</mfrac>")),
    "nested fraction": (
        "a/(b/c)",
        _mathml(
            "<mfrac>" + _mi("a") + "<mfrac>" + _mi("b") + _mi("c") + "</mfrac></mfrac>"
        ),
    ),
    "root with index": (
        "\u00b3\u221ax",
        _mathml("<mroot>" + _mi("x") + _mn("3") + "</mroot>"),
    ),
    "square root": ("\u221ax", _mathml("<msqrt>" + _mi("x") + "</msqrt>")),
    "scientific notation": (
        "3 \u00d7 10\u207b\u2074",
        _mathml(
            _row(
                _mn("3"),
                _mo("\u00d7"),
                "<msup>" + _mn("10") + _row(_mo("-"), _mn("4")) + "</msup>",
            )
        ),
    ),
    "power": ("x^2", _mathml("<msup>" + _mi("x") + _mn("2") + "</msup>")),
    "trigonometric": (
        "sin x + cos x",
        _mathml(_row(_mi("sin"), _mi("x"), _mo("+"), _mi("cos"), _mi("x"))),
    ),
    "logarithmic": (
        "log x = 2",
        _mathml(_row(_mi("log"), _mi("x"), _mo("="), _mn("2"))),
    ),
    "inequality": (
        "x >= 3",
        _mathml(_row(_mi("x"), _mo("\u2265"), _mn("3"))),
    ),
    "unit with exponent": (
        "m/s\u00b2",
        _mathml(
            "<mfrac>" + _mi("m") + "<msup>" + _mi("s") + _mn("2") + "</msup></mfrac>"
        ),
    ),
}

# Structures without a plain-text form: compare MathML evidence with MathML
# that is wrapped differently but means the same thing.
MATHML_ONLY = {
    "vector with arrow": (
        _mathml("<mover>" + _mi("v") + _mo("\u2192") + "</mover>"),
        _mathml(_row("<mover>" + _mi("v") + _mo("\u2192") + "</mover>")),
    ),
    "integral": (
        _mathml(
            "<msubsup>"
            + _mo("\u222b")
            + _mn("0")
            + _mi("a")
            + "</msubsup>"
            + _mi("f")
            + _mo("d")
            + _mi("x")
        ),
        _mathml(
            _row(
                "<msubsup>" + _mo("\u222b") + _mn("0") + _mi("a") + "</msubsup>",
                _row(_mi("f"), _mo("d"), _mi("x")),
            )
        ),
    ),
    "sum": (
        _mathml(
            "<munderover>"
            + _mo("\u2211")
            + _row(_mi("i"), _mo("="), _mn("1"))
            + _mi("n")
            + "</munderover>"
            + "<msub>"
            + _mi("a")
            + _mi("i")
            + "</msub>"
        ),
        _mathml(
            _row(
                "<munderover>"
                + _mo("\u2211")
                + _row(_mi("i"), _mo("="), _mn("1"))
                + _mi("n")
                + "</munderover>",
                "<msub>" + _mi("a") + _mi("i") + "</msub>",
            )
        ),
    ),
    "matrix": (
        _mathml(
            "<mtable><mtr><mtd>"
            + _mn("1")
            + "</mtd><mtd>"
            + _mn("2")
            + "</mtd></mtr></mtable>"
        ),
        _mathml(
            "<mtable><mtr><mtd>"
            + _row(_mn("1"))
            + "</mtd><mtd>"
            + _row(_mn("2"))
            + "</mtd></mtr></mtable>"
        ),
    ),
}


class DistinctionTests(unittest.TestCase):
    def test_parse_text_keeps_all_ten_pairs_distinct(self):
        self.assertEqual(len(PAIRS), 10)
        for a, b in PAIRS:
            with self.subTest(a=a, b=b):
                self.assertNotEqual(mathexpr.parse_text(a), mathexpr.parse_text(b))

    def test_mathml_keeps_all_ten_pairs_distinct(self):
        for a, b in PAIRS:
            with self.subTest(a=a, b=b):
                ma = mathexpr.to_mathml(mathexpr.parse_text(a))
                mb = mathexpr.to_mathml(mathexpr.parse_text(b))
                self.assertTrue(mathexpr.compare(a, ma)["match"])
                self.assertTrue(mathexpr.compare(b, mb)["match"])
                self.assertFalse(mathexpr.compare(a, mb)["match"])
                self.assertFalse(mathexpr.compare(b, ma)["match"])

    def test_text_evidence_inside_prose_distinguishes_pairs(self):
        for a, b in PAIRS:
            with self.subTest(a=a, b=b):
                mb = mathexpr.to_mathml(mathexpr.parse_text(b))
                self.assertFalse(mathexpr.compare("Find " + a + " now", mb)["match"])


class EquivalenceTests(unittest.TestCase):
    def test_text_matches_independent_mathml(self):
        for name, (text, ml) in EQUIVALENT.items():
            with self.subTest(name):
                self.assertEqual(
                    mathexpr.parse_text(text), mathexpr.parse_mathml(ml), name
                )
                self.assertTrue(mathexpr.compare(text, ml)["match"], name)

    def test_mathml_evidence_matches_equivalent_mathml(self):
        for name, (a, b) in MATHML_ONLY.items():
            with self.subTest(name):
                self.assertTrue(mathexpr.compare(a, b)["match"], name)

    def test_hyphen_and_minus_sign_are_equivalent(self):
        self.assertEqual(
            mathexpr.parse_text("x - y"), mathexpr.parse_text("x " + MINUS + " y")
        )
        ml = _mathml(_row(_mi("x"), _mo(MINUS), _mi("y")))
        self.assertTrue(mathexpr.compare("x - y", ml)["match"])
        ml_hyphen = _mathml(_row(_mi("x"), _mo("-"), _mi("y")))
        self.assertTrue(mathexpr.compare("x " + MINUS + " y", ml_hyphen)["match"])

    def test_fenced_fraction_operand_is_equivalent(self):
        bare = _mathml(
            "<mfrac>" + _row(_mi("a"), _mo("+"), _mi("b")) + _mi("c") + "</mfrac>"
        )
        fenced = _mathml(
            "<mfrac>"
            + _row(_mo("("), _mi("a"), _mo("+"), _mi("b"), _mo(")"))
            + _mi("c")
            + "</mfrac>"
        )
        self.assertTrue(mathexpr.compare("(a+b)/c", bare)["match"])
        self.assertTrue(mathexpr.compare("(a+b)/c", fenced)["match"])
        self.assertEqual(mathexpr.parse_mathml(bare), mathexpr.parse_mathml(fenced))


class RegressionTests(unittest.TestCase):
    def test_ascii_multi_char_operators_map_to_symbols(self):
        # Regression: ">=" stayed ASCII in parse_text but "\u2265" in MathML.
        for ascii_op, sym in (
            ("<=", "\u2264"),
            (">=", "\u2265"),
            ("!=", "\u2260"),
            ("->", "\u2192"),
        ):
            with self.subTest(op=ascii_op):
                self.assertEqual(
                    mathexpr.parse_text("a " + ascii_op + " b"),
                    mathexpr.parse_text("a " + sym + " b"),
                )

    def test_plus_changed_to_minus_in_mathml_fails(self):
        ml = _mathml(_row(_mi("x"), _mo("+"), _mi("y")))
        self.assertTrue(mathexpr.compare("x + y", ml)["match"])
        self.assertFalse(mathexpr.compare("x + y", ml.replace("+", "-"))["match"])
        self.assertFalse(mathexpr.compare("x + y", ml.replace("+", MINUS))["match"])

    def test_plus_corrected_to_minus_in_text_fails(self):
        self.assertFalse(mathexpr.compare_text("Find x + y.", "Find x - y.")["match"])
        self.assertTrue(mathexpr.compare_text("Find x + y.", "Find x + y.")["match"])

    def test_malformed_mathml_rejected(self):
        bad = [
            "<math><mi>x</mi>",
            "<mi>x</mi>",
            "<math><script>x</script></math>",
            "<math><mi x='1'>x</mi></math>",
            "<math><mfrac><mi>a</mi></mfrac></math>",
            "<math><mi></mi></math>",
            "<math>text<mi>x</mi></math>",
            "<math><mtable><mi>x</mi></mtable></math>",
        ]
        for ml in bad:
            with self.subTest(ml=ml):
                with self.assertRaises(ValueError):
                    mathexpr.parse_mathml(ml)
                r = mathexpr.compare("x", ml)
                self.assertFalse(r["match"])
                self.assertTrue(r["error"])


if __name__ == "__main__":
    unittest.main()
