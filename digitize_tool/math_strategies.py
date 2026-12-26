"""Shared Hypothesis strategies for normalized mathematical expression trees."""

from hypothesis import strategies as st

from digitize_tool import mathexpr
from digitize_tool.mathexpr import ARITY, node

_DIGITS = st.text(alphabet="0123456789.", min_size=1, max_size=5)
_IDS = st.one_of(
    st.sampled_from(["a", "b", "v", "\u03b8", "\u03bc", "sin", "cos", "\u0394"]),
    st.text(alphabet="abcdefg\u03b1\u03b2", min_size=1, max_size=3),
)
_OPS = st.sampled_from(
    [
        "+",
        mathexpr.MINUS,
        mathexpr.TIMES,
        "\u00f7",
        "/",
        "=",
        "\u2260",
        "<",
        ">",
        "\u2264",
        "\u2265",
        "\u00b1",
        "\u2192",
        "(",
        ")",
        ",",
    ]
)
# Free text includes quotes, backslashes, parentheses and spaces, which the
# canonical form must escape.
_TEXT = st.text(max_size=6)
# XML 1.0-legal free text: no surrogates, controls (other than tab, LF, CR)
# or the noncharacters U+FFFE and U+FFFF. Only to_mathml needs this.
_LEGAL_TEXT = st.text(
    st.characters(
        exclude_categories=["Cs", "Cc", "Cn"],
        include_characters="\t\n\r",
        exclude_characters="\ufffe\uffff",
    ),
    max_size=6,
)


def legal_text():
    """Free text restricted to XML 1.0-legal characters."""
    return _LEGAL_TEXT


def leaves(text=_TEXT):
    return st.one_of(
        _DIGITS.map(lambda v: node("num", v)),
        _IDS.map(lambda v: node("id", v)),
        _OPS.map(lambda v: node("op", v)),
        text.map(lambda v: node("text", v)),
    )


def _row(kids):
    flat = []
    for c in kids:
        flat.extend(c[2] if c[0] == "row" else [c])
    return node("row", "", flat)


def _extend(children):
    fixed = [
        st.builds(
            lambda k, c: node(k, "", c),
            st.just(kind),
            st.lists(children, min_size=n, max_size=n),
        )
        for kind, n in ARITY.items()
        if n is not None and kind not in ("td",)
    ]
    rows = st.lists(children, min_size=2, max_size=4).map(_row)
    td = children.map(lambda c: node("td", "", [c]))
    tr = st.lists(td, min_size=0, max_size=3).map(lambda k: node("tr", "", k))
    table = st.lists(tr, min_size=0, max_size=3).map(lambda k: node("table", "", k))
    return st.one_of(*fixed, rows, td, table)


def trees(max_leaves=12, text=_TEXT):
    """Normalized expression trees (no single-child rows, flattened rows).

    Trees are filtered through ``mathexpr.normalize`` so every generated value
    is a fixed point of normalization. The default ``text`` strategy is wide
    (any character, for canonical tests); use ``legal_trees`` for MathML.
    """
    return st.recursive(leaves(text), _extend, max_leaves=max_leaves).filter(
        lambda t: mathexpr.normalize(t) == t
    )


def legal_trees(max_leaves=12):
    """Trees whose text is XML 1.0-legal, valid input for ``to_mathml``."""
    return trees(max_leaves, legal_text())
