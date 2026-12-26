"""Property tests for mutation detection in expression comparison."""

import unittest

from hypothesis import given, settings
from hypothesis import strategies as st

from digitize_tool import mathexpr

UNITS = ["kg", "cm", "mm", "km"]
VARS = ["x", "y", "z", "t"]


@st.composite
def exprs(draw):
    """A structured expression: terms joined by +/-, with optional features."""
    n = draw(st.integers(2, 4))
    terms = []
    for _ in range(n):
        whole = draw(st.integers(1, 99))
        frac = draw(st.sampled_from(["", "", "5", "25", "7"]))
        terms.append(
            {
                "coef": f"{whole}.{frac}" if frac else str(whole),
                "var": draw(st.sampled_from(VARS)),
                "exp": draw(st.one_of(st.none(), st.integers(2, 9))),
                "script": draw(st.sampled_from(["^", "_"])),
                "unit": None,
            }
        )
    terms[-1]["unit"] = draw(st.one_of(st.none(), st.sampled_from(UNITS)))
    ops = [draw(st.sampled_from(["+", "-"])) for _ in range(n - 1)]
    return {"terms": terms, "ops": ops, "lead": draw(st.sampled_from(["", "-"]))}


def render(e):
    out = e["lead"]
    for i, t in enumerate(e["terms"]):
        if i:
            out += " " + e["ops"][i - 1] + " "
        out += t["coef"] + t["var"]
        if t["exp"] is not None:
            out += t["script"] + str(t["exp"])
        if t["unit"]:
            out += " " + t["unit"]
    return out


def copy(e):
    return {
        "terms": [dict(t) for t in e["terms"]],
        "ops": list(e["ops"]),
        "lead": e["lead"],
    }


def mutations(e):
    """Yield (name, mutated expression) for every applicable single mutation."""
    for i, op in enumerate(e["ops"]):
        m = copy(e)
        m["ops"][i] = "-" if op == "+" else "+"
        yield "swap-operator", m
    m = copy(e)
    m["lead"] = "-" if e["lead"] == "" else ""
    yield "flip-sign", m
    for i, t in enumerate(e["terms"]):
        if t["exp"] is not None:
            m = copy(e)
            m["terms"][i]["exp"] = t["exp"] + 1
            yield "change-exponent", m
            m = copy(e)
            m["terms"][i]["script"] = "_" if t["script"] == "^" else "^"
            yield "sup-to-sub", m
        c = t["coef"]
        m = copy(e)
        m["terms"][i]["coef"] = c.replace(".", "") if "." in c else c + "0"
        yield "change-digit", m
        if "." in c:
            m = copy(e)
            m["terms"][i]["coef"] = "0." + c.replace(".", "")
            yield "move-decimal", m
        if t["unit"]:
            m = copy(e)
            m["terms"][i]["unit"] = None
            yield "remove-unit", m
    m = copy(e)
    m["terms"][0]["var"] = "w"
    yield "change-variable", m


class MutationDetectionProperties(unittest.TestCase):
    # Feature: m41-exam-digitization, Property 4
    # Property 4: Mutations are detected
    # **Validates: Requirements 5.8, 5.9**
    @settings(max_examples=200, deadline=None, derandomize=True)
    @given(exprs())
    def test_every_single_mutation_is_reported_as_mismatch(self, e):
        s = render(e)
        original = mathexpr.parse_text(s)
        # Control: the unmutated expression matches its own MathML.
        self.assertTrue(mathexpr.compare(s, mathexpr.to_mathml(original))["match"], s)
        for name, m in mutations(e):
            ms = render(m)
            mutated = mathexpr.parse_text(ms)
            self.assertNotEqual(
                mathexpr.canonical(mutated), mathexpr.canonical(original), (name, s, ms)
            )
            result = mathexpr.compare(s, mathexpr.to_mathml(mutated))
            self.assertIs(result["match"], False, (name, s, ms))


class MutationExamples(unittest.TestCase):
    def test_sup_to_sub(self):
        r = mathexpr.compare("x^2", mathexpr.to_mathml(mathexpr.parse_text("x_2")))
        self.assertIs(r["match"], False)

    def test_removed_unit(self):
        r = mathexpr.compare("5 kg", mathexpr.to_mathml(mathexpr.parse_text("5")))
        self.assertIs(r["match"], False)


if __name__ == "__main__":
    unittest.main()
