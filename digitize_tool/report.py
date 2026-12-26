"""Self-contained offline review report (``review.html``).

The report is inert: one static document with no scripts, no external
resources and a restrictive Content-Security-Policy. Every extracted string is
HTML-escaped. Source crops are embedded only after ``render.asset`` validates
the path and PNG header. MathML is shown only after ``mathexpr.parse_mathml``
accepts it, and is re-serialised from the parsed tree.

Reports contain source content, so they are private artifacts and are never
committed.
"""

import json
from html import escape
from xml.etree.ElementTree import tostring

from defusedxml.ElementTree import fromstring

from .mathexpr import parse_mathml
from .render import asset, data

RANK = {"P0": 0, "P1": 1, "P2": 2}
CSP = "default-src 'none'; img-src data:; style-src 'unsafe-inline'"
INSTRUCTIONS = (
    "Compare the crop with the extracted text. Fix any difference with the "
    "correct action using this item's path, value and digest, then confirm it. "
    "Confirmation applies only to the exact content shown."
)
STYLE = (
    "body{font:14px/1.4 sans-serif;margin:1.5em;max-width:60em}"
    "article{border:1px solid #888;padding:.6em 1em;margin:1em 0}"
    "article.P0{border-color:#b00020;border-width:2px}"
    "article.P1{border-color:#c77700}"
    "h2{font-size:1.1em;margin:.2em 0}"
    "dl{display:grid;grid-template-columns:10em 1fr;gap:.2em .8em}"
    "dt{font-weight:bold}dd{margin:0;overflow-wrap:anywhere}"
    "pre{white-space:pre-wrap;margin:0}img{max-width:100%;border:1px solid #ccc}"
)


def rank(item):
    return RANK.get(item.get("priority") if isinstance(item, dict) else None, 3)


def order(review):
    """Items sorted P0, P1, P2 (unknown last), then page and question."""

    def key(item):
        item = item if isinstance(item, dict) else {}
        page = item.get("page")
        return (
            rank(item),
            page if isinstance(page, int | float) and not isinstance(page, bool) else 0,
            str(item.get("question", "")),
        )

    return sorted(review, key=key)


def text(value):
    """Escaped text for any JSON value."""
    if value is None:
        return ""
    if isinstance(value, str):
        return escape(value)
    return escape(json.dumps(value, ensure_ascii=False, sort_keys=True, default=str))


def safe_mathml(expr):
    """Re-serialised MathML when valid, else None."""
    if not isinstance(expr, str):
        return None
    try:
        parse_mathml(expr)
        return tostring(fromstring(expr), encoding="unicode")
    except (ValueError, SyntaxError):
        return None


def crop(item, w):
    key = item.get("crop")
    if not isinstance(key, str) or w is None:
        return ""
    try:
        raw = asset(w, key).read_bytes()
    except (OSError, ValueError):
        return "<p>Source crop unavailable.</p>"
    return '<img alt="Source crop" src="' + data(raw, "image/png") + '">'


def malayalam(item):
    value = item.get("value")
    return isinstance(value, dict) and value.get("lang") == "ml"


def row(label, body):
    return "<dt>" + escape(label) + "</dt><dd>" + body + "</dd>" if body else ""


def entry(item, w):
    value = item.get("value")
    node = value if isinstance(value, dict) else {}
    shown = node.get("text") if node else value
    math = node.get("math") or node.get("math_evidence")
    rendered = safe_mathml(math)
    priority = item.get("priority")
    name = priority if priority in RANK else "P2"
    body = "".join(
        [
            row("Page", text(item.get("page"))),
            row("Path", text(item.get("path"))),
            row("Source crop", crop(item, w)),
            row("Extracted text", "<pre>" + text(shown) + "</pre>"),
            row("Candidate", "<pre>" + text(item.get("candidate")) + "</pre>")
            if item.get("candidate") is not None
            else "",
            row("MathML", rendered) if rendered else "",
            row("MathML source", "<pre>" + text(math) + "</pre>") if math else "",
            row("Canonical forms", "<pre>" + text(item.get("canonical")) + "</pre>")
            if item.get("canonical")
            else "",
            row("Confidence", text(item.get("confidence"))),
            row("Reason", text(item.get("reason"))),
            row("Priority", text(priority)),
            row("Digest", text(item.get("digest"))),
            row("Instructions", text(item.get("instructions") or INSTRUCTIONS)),
        ]
    )
    return (
        f'<article class="{name}"><h2>Question {text(item.get("question"))}'
        f" · {text(priority)}</h2><dl>{body}</dl></article>"
    )


def html(review, doc, w):
    """Build the complete report document."""
    doc = doc or {}
    langs = doc.get("question_languages") or ["en"]
    items = [i for i in review if isinstance(i, dict)]
    if "ml" not in langs:
        items = [i for i in items if not malayalam(i)]
    items = order(items)
    counts = {p: sum(i.get("priority") == p for i in items) for p in RANK}
    summary = ", ".join(f"{p}: {n}" for p, n in counts.items())
    return (
        "<!doctype html><html><head><meta charset=utf-8>"
        f'<meta http-equiv="Content-Security-Policy" content="{escape(CSP)}">'
        "<title>Review report</title>"
        f"<style>{STYLE}</style></head><body>"
        "<h1>Review report</h1>"
        "<p>Private draft. Do not commit or publish.</p>"
        f"<p>Items: {len(items)} ({escape(summary)})</p>"
        + "".join(entry(i, w) for i in items)
        + "</body></html>\n"
    )
