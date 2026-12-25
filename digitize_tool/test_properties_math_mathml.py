"""Property tests for rejection of disallowed MathML."""

import unittest
from xml.sax.saxutils import quoteattr

from hypothesis import given, settings
from hypothesis import strategies as st

from digitize_tool import mathexpr

NAME = st.from_regex(r"[A-Za-z_][A-Za-z0-9_]{0,10}", fullmatch=True).filter(
    lambda s: not s.lower().startswith("xml")
)
ELEMENT = NAME.filter(lambda s: s not in mathexpr.ALLOWED)
ATTR_VALUE = st.text(
    alphabet=st.characters(blacklist_categories=("Cs", "Cc")), max_size=10
)
# Valid documents per allowed element, with a slot for the attribute list.
TEMPLATES = {
    "math": "<math{a}><mn>1</mn></math>",
    "mrow": "<math><mrow{a}><mn>1</mn></mrow></math>",
    "mi": "<math><mi{a}>x</mi></math>",
    "mn": "<math><mn{a}>2</mn></math>",
    "mo": "<math><mo{a}>+</mo></math>",
    "mtext": "<math><mtext{a}>m</mtext></math>",
    "mfrac": "<math><mfrac{a}><mn>1</mn><mn>2</mn></mfrac></math>",
    "msup": "<math><msup{a}><mi>x</mi><mn>2</mn></msup></math>",
    "msqrt": "<math><msqrt{a}><mn>4</mn></msqrt></math>",
}


class DisallowedMathMLProperties(unittest.TestCase):
    def test_templates_valid_without_attributes(self):
        for xml in TEMPLATES.values():
            mathexpr.parse_mathml(xml.format(a=""))

    # Feature: m41-exam-digitization, Property 5
    # Property 5: Disallowed MathML is rejected
    # **Validates: Requirements 5.6**
    @settings(max_examples=200, deadline=None, derandomize=True)
    @given(ELEMENT, st.sampled_from(["child", "sibling", "nested"]))
    def test_unknown_element_rejected(self, name, where):
        inner = f"<{name}>1</{name}>"
        xml = {
            "child": "<math>" + inner + "</math>",
            "sibling": "<math><mn>1</mn>" + inner + "</math>",
            "nested": "<math><mrow><mn>1</mn>" + inner + "</mrow></math>",
        }[where]
        with self.assertRaises(ValueError):
            mathexpr.parse_mathml(xml)

    # Feature: m41-exam-digitization, Property 5
    # **Validates: Requirements 5.6**
    @settings(max_examples=200, deadline=None, derandomize=True)
    @given(st.sampled_from(sorted(TEMPLATES)), NAME, ATTR_VALUE)
    def test_attribute_on_allowed_element_rejected(self, tag, attr, value):
        attrs = " " + attr + "=" + quoteattr(value)
        with self.assertRaises(ValueError):
            mathexpr.parse_mathml(TEMPLATES[tag].format(a=attrs))


if __name__ == "__main__":
    unittest.main()
