"""Property test for minus code-point invariance in plain-text parsing."""

import unittest

from hypothesis import HealthCheck, given, settings
from hypothesis import strategies as st

from digitize_tool import mathexpr

MINUS = "\u2212"

_ATOMS = st.sampled_from(
    [
        "a",
        "b",
        "x",
        "v",
        "\u03b8",
        "2",
        "3.5",
        "10",
        "0.25",
        "sin x",
        "cos \u03b8",
        "(a + b)",
        "(x \u2212 1)",
        "m/s",
        "\u221a2",
        "x\u00b2",
    ]
)
_OPS = st.sampled_from(["+", MINUS, "\u00d7", "=", "/", "<", "\u2264"])


@st.composite
def minus_expressions(draw):
    """Plain-text expressions that always contain at least one U+2212."""
    parts = []
    for i in range(draw(st.integers(1, 4))):
        if i:
            parts.append(f" {draw(_OPS)} ")
        if draw(st.booleans()):
            parts.append(MINUS)  # unary minus
        atom = draw(_ATOMS)
        parts.append(atom)
        if draw(st.booleans()):
            parts.append(
                "^"
                + (MINUS if draw(st.booleans()) else "")
                + draw(st.sampled_from(["1", "2", "n"]))
            )
    parts.append(f" {MINUS} ")
    parts.append(draw(_ATOMS))
    return "".join(parts)


class MinusCodePointInvariance(unittest.TestCase):
    # Feature: m41-exam-digitization, Property 3
    # Property 3: Minus code-point invariance
    # **Validates: Requirements 5.5**
    @settings(
        max_examples=200,
        deadline=None,
        derandomize=True,
        suppress_health_check=[HealthCheck.too_slow],
    )
    @given(minus_expressions(), st.data())
    def test_hyphen_for_minus_does_not_change_canonical(self, s, data):
        positions = [i for i, ch in enumerate(s) if ch == MINUS]
        chosen = set(data.draw(st.lists(st.sampled_from(positions), unique=True)))
        t = "".join("-" if i in chosen else ch for i, ch in enumerate(s))
        self.assertEqual(
            mathexpr.canonical(mathexpr.parse_text(t)),
            mathexpr.canonical(mathexpr.parse_text(s)),
            (s, t),
        )


if __name__ == "__main__":
    unittest.main()
