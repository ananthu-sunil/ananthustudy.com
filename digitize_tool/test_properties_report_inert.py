"""Property test: the review report is inert."""

import re
import unittest
from html import escape
from html.parser import HTMLParser

from hypothesis import given, settings
from hypothesis import strategies as st

from digitize_tool import report

MARK = "QZ"
FRAGMENTS = [
    "<script>alert(1)</script>",
    "<img src=http://evil.example/x.png>",
    '<a href="https://evil.example">x</a>',
    "<link rel=stylesheet href=http://e/x.css>",
    "<style>@import url(http://e/x.css)</style>",
    "<math><mi>x</mi></math>",
    "<math><script/></math>",
    "http://evil.example",
    "https://evil.example",
    '"onload="x',
    "&amp;",
    "&",
    "<",
    ">",
    '"',
    "'",
]
text_values = st.lists(
    st.one_of(st.sampled_from(FRAGMENTS), st.text(max_size=12)), max_size=5
).map("".join)
markers = st.builds("{0}{1}{0}".format, st.just(MARK), text_values)
fields = st.one_of(st.none(), markers)
nodes = st.fixed_dictionaries(
    {},
    optional={
        "text": markers,
        "math": markers,
        "math_evidence": markers,
        "lang": st.sampled_from(["en", "ml", "x"]),
    },
)
items = st.fixed_dictionaries(
    {"priority": st.sampled_from(["P0", "P1", "P2", "P9"])},
    optional={
        "question": markers,
        "page": st.one_of(st.integers(), markers),
        "path": fields,
        "reason": fields,
        "candidate": fields,
        "crop": markers,
        "digest": fields,
        "confidence": st.one_of(st.floats(allow_nan=False), markers),
        "instructions": fields,
        "canonical": st.one_of(markers, st.lists(markers, max_size=2)),
        "value": st.one_of(markers, nodes),
    },
)

URL_ATTRS = {
    "src", "href", "srcset", "poster", "data", "action", "formaction",
    "background", "cite", "longdesc", "xlink:href", "ping", "manifest",
}  # fmt: skip
EXTERNAL = re.compile(r"https?:", re.IGNORECASE)


class Scan(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.tags = []
        self.refs = []
        self.styles = []
        self.metas = []
        self.attrs = []
        self._style = False

    def handle_starttag(self, tag, attrs):
        self.tags.append(tag)
        self._style = tag == "style"
        for name, value in attrs:
            self.attrs.append((tag, name, value or ""))
            if name in URL_ATTRS:
                self.refs.append((tag, name, value or ""))
        if tag == "meta":
            self.metas.append(dict(attrs))

    def handle_endtag(self, tag):
        if tag == "style":
            self._style = False

    def handle_data(self, data):
        if self._style:
            self.styles.append(data)


class ReportInertProperty(unittest.TestCase):
    # Feature: m41-exam-digitization, Property 16: Review report is inert
    # **Validates: Requirements 16.4, 16.5**
    @settings(max_examples=150, deadline=None)
    @given(st.lists(items, max_size=4), st.sampled_from([["en"], ["en", "ml"]]))
    def test_report_is_inert(self, review, langs):
        out = report.html(review, {"question_languages": langs}, None)
        scan = Scan()
        scan.feed(out)
        scan.close()

        # No script elements and no event-handler attributes.
        self.assertNotIn("script", scan.tags)
        for tag, name, _ in scan.attrs:
            self.assertFalse(name.startswith("on"), (tag, name))

        # No element other than the static skeleton and img with data: URIs.
        allowed = {
            "html", "head", "meta", "title", "style", "body", "h1", "p",
            "article", "h2", "dl", "dt", "dd", "pre", "img", "math",
        }  # fmt: skip
        for tag in scan.tags:
            if tag not in allowed:
                self.assertIn(tag, {"mi", "mn", "mo", "mrow", "mfrac", "msup",
                                    "msub", "msqrt", "mroot", "mtext", "mover",
                                    "munder", "msubsup", "mtable", "mtr", "mtd",
                                    "munderover", "mfenced", "mspace", "mstyle",
                                    "mpadded", "menclose"})  # fmt: skip

        # No http:/https: in any resource reference, style, or meta.
        for tag, name, value in scan.refs:
            self.assertNotRegex(value, EXTERNAL)
            if tag == "img" and name == "src":
                self.assertTrue(value.startswith("data:image/png;base64,"))
        for sheet in scan.styles:
            self.assertNotRegex(sheet, EXTERNAL)
            self.assertNotIn("@import", sheet)
            self.assertNotIn("url(", sheet)
        for meta in scan.metas:
            self.assertIn(meta.get("http-equiv"), {None, "Content-Security-Policy"})
            self.assertNotRegex(meta.get("content") or "", EXTERNAL)
        self.assertIn("Content-Security-Policy", out)

        # Every input string needing escaping appears only in escaped form.
        for s in strings(review):
            if escape(s) != s:
                self.assertNotIn(s, out)


def strings(obj):
    if isinstance(obj, str):
        if obj.startswith(MARK):
            yield obj
    elif isinstance(obj, dict):
        for v in obj.values():
            yield from strings(v)
    elif isinstance(obj, list):
        for v in obj:
            yield from strings(v)


if __name__ == "__main__":
    unittest.main()
