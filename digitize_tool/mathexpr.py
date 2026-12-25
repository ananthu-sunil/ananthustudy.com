"""Normalized mathematical expression trees.

A node is a tuple ``(kind, value, children)``. ``children`` is a tuple of
nodes. Leaves (``num``, ``id``, ``op``, ``text``) carry their text in
``value``; all other kinds carry ``""``.

Input contract
--------------
* Trees returned by ``parse_text`` and ``parse_mathml`` are always XML 1.0
  legal: ``parse_text`` drops XML-illegal characters from its input first (see
  ``sanitize``) and ``parse_mathml`` rejects them. The input string passed to
  ``parse_text`` is never modified, so callers keep the raw extraction evidence
  and can use ``xml_illegal`` to find out what was dropped.
* ``to_mathml`` accepts only XML-legal trees. It raises ``ValueError`` naming
  the node kind and the offending code points instead of emitting XML that
  ``parse_mathml`` would reject.
* ``canonical`` and ``from_canonical`` accept any string. The canonical form
  is JSON-escaped, so it round-trips even with XML-illegal characters.
"""

import json
import re
from xml.sax.saxutils import escape

from defusedxml.ElementTree import fromstring

LEAVES = ("num", "id", "op", "text")
# kind -> fixed child count (None means any count)
ARITY = {
    "row": None,
    "frac": 2,
    "sup": 2,
    "sub": 2,
    "subsup": 3,
    "sqrt": 1,
    "root": 2,
    "over": 2,
    "under": 2,
    "underover": 3,
    "table": None,
    "tr": None,
    "td": 1,
}
KINDS = LEAVES + tuple(ARITY)

# MathML element -> tree kind
ALLOWED = {
    "math": "row",
    "mi": "id",
    "mn": "num",
    "mo": "op",
    "mtext": "text",
    "mrow": "row",
    "mfrac": "frac",
    "msup": "sup",
    "msub": "sub",
    "msubsup": "subsup",
    "msqrt": "sqrt",
    "mroot": "root",
    "mover": "over",
    "munder": "under",
    "munderover": "underover",
    "mtable": "table",
    "mtr": "tr",
    "mtd": "td",
}
TAGS = {kind: tag for tag, kind in ALLOWED.items() if tag != "math"}
TAGS["row"] = "mrow"

MINUS = "\u2212"
TIMES = "\u00d7"
OP_MAP = {"-": MINUS, "*": TIMES, "\u00b7": TIMES}


_ILLEGAL = re.compile("[^\t\n\r\x20-\ud7ff\ue000-\ufffd\U00010000-\U0010ffff]")


def xml_illegal(s):
    """Return ``[(index, char), ...]`` for each XML 1.0-illegal char in ``s``."""
    return [(m.start(), m.group()) for m in _ILLEGAL.finditer(s)]


def sanitize(s):
    """Return ``s`` without XML 1.0-illegal characters (``s`` is unchanged)."""
    return _ILLEGAL.sub("", s)


def code_points(chars):
    """Format characters as ``U+001F`` style code points."""
    return ", ".join(f"U+{ord(c):04X}" for c in chars)


def node(kind, value="", children=()):
    return (kind, value, tuple(children))


def _fence_wrapped(n):
    if n[0] != "row" or len(n[2]) < 3:
        return False
    first, last = n[2][0], n[2][-1]
    if first[:2] != ("op", "(") or last[:2] != ("op", ")"):
        return False
    depth = 0
    for i, c in enumerate(n[2]):
        if c[0] == "op" and c[1] == "(":
            depth += 1
        elif c[0] == "op" and c[1] == ")":
            depth -= 1
            if depth == 0 and i < len(n[2]) - 1:
                return False
    return depth == 0


def _strip_fence(n):
    while _fence_wrapped(n):
        n = normalize(node("row", "", n[2][1:-1]))
    return n


def normalize(n):
    """Return the normalized form of a node (idempotent)."""
    kind, value, kids = n
    if kind == "op":
        return node("op", OP_MAP.get(value, value))
    if kind in LEAVES:
        return node(kind, value)
    kids = [normalize(c) for c in kids]
    if kind == "row":
        flat = []
        for c in kids:
            flat.extend(c[2] if c[0] == "row" else [c])
        for i, c in enumerate(flat):
            if (
                c[0] in ("id", "op")
                and c[1] in ("x", "X")
                and 0 < i < len(flat) - 1
                and flat[i - 1][0] == "num"
                and flat[i + 1][0] == "num"
            ):
                flat[i] = node("op", TIMES)
        return flat[0] if len(flat) == 1 else node("row", "", flat)
    if kind == "frac":
        kids = [_strip_fence(c) for c in kids]
    elif kind in ("sqrt", "td") and len(kids) != 1:
        kids = [normalize(node("row", "", kids))]
    return node(kind, "", kids)


def _convert(el):
    tag = el.tag
    if tag not in ALLOWED:
        raise ValueError("Disallowed MathML element: " + str(tag))
    if el.attrib:
        raise ValueError("MathML attributes are not allowed")
    kind = ALLOWED[tag]
    children = list(el)
    if kind in LEAVES:
        if children:
            raise ValueError("<" + tag + "> cannot contain elements")
        text = el.text or ""
        if kind != "text":
            text = text.strip()
            if not text:
                raise ValueError("<" + tag + "> is empty")
        return node(kind, text)
    if (el.text or "").strip() or any((c.tail or "").strip() for c in children):
        raise ValueError("Unexpected text inside <" + tag + ">")
    kids = [_convert(c) for c in children]
    if tag == "mtr" and any(c[0] != "td" for c in kids):
        raise ValueError("<mtr> may contain only <mtd>")
    if tag == "mtable" and any(c[0] != "tr" for c in kids):
        raise ValueError("<mtable> may contain only <mtr>")
    if kind in ("tr", "table", "row", "sqrt", "td"):
        return node(kind, "", kids)
    if len(kids) != ARITY[kind]:
        raise ValueError("<" + tag + "> needs " + str(ARITY[kind]) + " children")
    return node(kind, "", kids)


def parse_mathml(xml):
    """Parse plain MathML into a normalized tree or raise ValueError."""
    try:
        root = fromstring(xml)
    except ValueError:
        raise
    except Exception as e:
        raise ValueError("Malformed MathML: " + str(e)) from e
    if root.tag != "math":
        raise ValueError("Root element must be <math>")
    return normalize(_convert(root))


def canonical(n):
    kind, value, kids = n
    if kind in LEAVES:
        return "(" + kind + " " + json.dumps(value) + ")"
    return "(" + " ".join([kind] + [canonical(c) for c in kids]) + ")"


def from_canonical(s):
    pos = 0

    def skip():
        nonlocal pos
        while pos < len(s) and s[pos] == " ":
            pos += 1

    def parse():
        nonlocal pos
        if pos >= len(s) or s[pos] != "(":
            raise ValueError("Expected '(' at " + str(pos))
        pos += 1
        start = pos
        while pos < len(s) and s[pos] not in " )":
            pos += 1
        kind = s[start:pos]
        if kind not in KINDS:
            raise ValueError("Unknown node kind: " + kind)
        skip()
        if kind in LEAVES:
            decoder = json.JSONDecoder()
            value, end = decoder.raw_decode(s, pos)
            if not isinstance(value, str):
                raise ValueError("Leaf value must be a string")
            pos = end
            skip()
            kids = []
        else:
            value = ""
            kids = []
            while pos < len(s) and s[pos] == "(":
                kids.append(parse())
                skip()
        if pos >= len(s) or s[pos] != ")":
            raise ValueError("Expected ')' at " + str(pos))
        pos += 1
        return node(kind, value, kids)

    result = parse()
    if pos != len(s):
        raise ValueError("Trailing data in canonical form")
    return result


def _xml(n):
    kind, value, kids = n
    if kind in LEAVES:
        bad = xml_illegal(value)
        if bad:
            raise ValueError(
                f"Cannot write MathML: <{kind}> node value contains XML 1.0-illegal "
                f"character(s) {code_points(c for _, c in bad)}; "
                "remove them with mathexpr.sanitize() first"
            )
        tag = TAGS[kind]
        return "<" + tag + ">" + escape(value, {"\r": "&#13;"}) + "</" + tag + ">"
    tag = TAGS[kind]
    return "<" + tag + ">" + "".join(_xml(c) for c in kids) + "</" + tag + ">"


def to_mathml(n):
    return "<math>" + _xml(n) + "</math>"


# ---------------------------------------------------------------------------
# Plain-text parser and math segment detection
# ---------------------------------------------------------------------------

NAMES = [
    "sin",
    "cos",
    "tan",
    "cot",
    "sec",
    "cosec",
    "log",
    "ln",
    "exp",
    "lim",
    "kg",
    "cm",
    "mm",
    "km",
    "Hz",
    "rad",
    "mol",
    "mV",
    "kPa",
]
_NAMES_BY_LENGTH = sorted(NAMES, key=len, reverse=True)

_SUP = dict(
    zip(
        "\u2070\u00b9\u00b2\u00b3\u2074\u2075\u2076\u2077\u2078\u2079\u207a\u207b\u207f",
        "0123456789+-n",
    )
)
_SUB = dict(
    zip(
        "\u2080\u2081\u2082\u2083\u2084\u2085\u2086\u2087\u2088\u2089\u208a\u208b\u2090\u2091\u2093\u2099",
        "0123456789+-aexn",
    )
)
_NUM = re.compile(r"[0-9]+(?:\.[0-9]+)?|\.[0-9]+")
_LATIN = re.compile(r"[A-Za-z]+")
_GREEK = re.compile(r"[\u0391-\u03a9\u03b1-\u03c9\u00b5]")
_MULTI_OPS = {"<=": "\u2264", ">=": "\u2265", "!=": "\u2260", "->": "\u2192"}
_SIGNS = ("+", "-", MINUS)


def _split_letters(run):
    """Split a Latin letter run into known names and single letters."""
    out = []
    i = 0
    while i < len(run):
        for name in _NAMES_BY_LENGTH:
            if run.startswith(name, i):
                out.append(name)
                i += len(name)
                break
        else:
            out.append(run[i])
            i += 1
    return out


def _tokenize(s):
    """Return tokens ``(kind, value, raw)``."""
    toks = []
    i, n = 0, len(s)
    while i < n:
        c = s[i]
        if c.isspace():
            i += 1
            continue
        m = _NUM.match(s, i)
        if m:
            toks.append(("num", m.group(), m.group()))
            i = m.end()
            continue
        if c in _SUP:
            j = i
            while j < n and s[j] in _SUP:
                j += 1
            mapped = "".join(_SUP[ch] for ch in s[i:j])
            if j < n and s[j] == "\u221a":
                toks.append(("root", mapped, s[i : j + 1]))
                j += 1
            else:
                toks.append(("sup", mapped, s[i:j]))
            i = j
            continue
        if c in _SUB:
            j = i
            while j < n and s[j] in _SUB:
                j += 1
            toks.append(("sub", "".join(_SUB[ch] for ch in s[i:j]), s[i:j]))
            i = j
            continue
        if c == "\u221a":
            toks.append(("sqrt", c, c))
        elif c == "^":
            toks.append(("caret", c, c))
        elif c == "_":
            toks.append(("under", c, c))
        elif c == "{":
            toks.append(("lbrace", c, c))
        elif c == "}":
            toks.append(("rbrace", c, c))
        elif _LATIN.match(s, i):
            m = _LATIN.match(s, i)
            for name in _split_letters(m.group()):
                toks.append(("id", name, name))
            i = m.end()
            continue
        elif _GREEK.match(c):
            toks.append(("id", "\u03bc" if c == "\u00b5" else c, c))
        elif s[i : i + 2] in _MULTI_OPS:
            toks.append(("op", _MULTI_OPS[s[i : i + 2]], s[i : i + 2]))
            i += 2
            continue
        elif c.isalpha():
            toks.append(("id", c, c))
        else:
            toks.append(("op", c, c))
        i += 1
    return toks


def _row_of(items):
    items = list(items)
    return items[0] if len(items) == 1 else node("row", "", items)


def _script_node(mapped):
    items = []
    i = 0
    while i < len(mapped):
        ch = mapped[i]
        if ch.isdigit():
            j = i
            while j < len(mapped) and mapped[j].isdigit():
                j += 1
            items.append(node("num", mapped[i:j]))
            i = j
            continue
        items.append(node("op", ch) if ch in "+-" else node("id", ch))
        i += 1
    return _row_of(items)


class _Parser:
    def __init__(self, toks):
        self.t = toks
        self.match = {}
        stack = []
        for i, (k, v, _) in enumerate(toks):
            if (k == "op" and v == "(") or k == "lbrace":
                stack.append(i)
            elif stack and (
                (k == "op" and v == ")" and toks[stack[-1]][0] == "op")
                or (k == "rbrace" and toks[stack[-1]][0] == "lbrace")
            ):
                self.match[stack.pop()] = i

    def seq(self, lo, hi):
        items = []
        i = lo
        while i < hi:
            n, i = self.term(i, hi)
            items.append(n)
        return items

    def atom_start(self, i, hi):
        if i >= hi:
            return False
        k, v, _ = self.t[i]
        if k in ("num", "id", "sqrt", "root"):
            return True
        return k == "op" and v == "(" and i in self.match and self.match[i] < hi

    def term(self, i, hi):
        if self.atom_start(i, hi):
            left, i = self.scripted(i, hi)
            while (
                i + 1 < hi
                and self.t[i][:2] == ("op", "/")
                and self.atom_start(i + 1, hi)
            ):
                right, i = self.scripted(i + 1, hi)
                left = node("frac", "", [left, right])
            return left, i
        k, v, raw = self.t[i]
        return node("op", v if k == "op" else raw), i + 1

    def atom(self, i, hi):
        k, v, raw = self.t[i]
        if k in ("num", "id"):
            return node(k, v), i + 1
        if k == "op":
            m = self.match[i]
            inner = self.seq(i + 1, m)
            return node("row", "", [node("op", "("), *inner, node("op", ")")]), m + 1
        if self.atom_start(i + 1, hi):
            arg, j = self.scripted(i + 1, hi)
            arg = _strip_fence(arg)
            if k == "sqrt":
                return node("sqrt", "", [arg]), j
            return node("root", "", [arg, _script_node(v)]), j
        return node("op", "\u221a" if k == "sqrt" else raw), i + 1

    def operand(self, j, hi):
        """Operand of ``^`` or ``_``; returns (node, next) or None."""
        sign = None
        if j < hi and self.t[j][0] == "op" and self.t[j][1] in _SIGNS:
            sign = node("op", self.t[j][1])
            j += 1
        if j >= hi:
            return None
        k, v, _ = self.t[j]
        if k in ("num", "id"):
            n, nj = node(k, v), j + 1
        elif k == "lbrace" and j in self.match and self.match[j] < hi:
            inner = self.seq(j + 1, self.match[j])
            if not inner:
                return None
            n, nj = _row_of(inner), self.match[j] + 1
        elif k == "op" and v == "(" and j in self.match and self.match[j] < hi:
            n, nj = self.atom(j, hi)
            n = _strip_fence(n)
        else:
            return None
        if sign:
            n = node("row", "", [sign, n])
        return n, nj

    def scripted(self, i, hi):
        base, j = self.atom(i, hi)
        sub = sup = None
        while j < hi:
            k = self.t[j][0]
            if k in ("sup", "sub"):
                s, nj = _script_node(self.t[j][1]), j + 1
            elif k in ("caret", "under"):
                r = self.operand(j + 1, hi)
                if r is None:
                    break
                s, nj = r
                k = "sup" if k == "caret" else "sub"
            else:
                break
            if (k == "sup" and sup is not None) or (k == "sub" and sub is not None):
                base = _build_script(base, sub, sup)
                sub = sup = None
            if k == "sup":
                sup = s
            else:
                sub = s
            j = nj
        return _build_script(base, sub, sup), j


def _build_script(base, sub, sup):
    if sub is not None and sup is not None:
        return node("subsup", "", [base, sub, sup])
    if sup is not None:
        return node("sup", "", [base, sup])
    if sub is not None:
        return node("sub", "", [base, sub])
    return base


def parse_text(s):
    """Parse a plain-text expression into a normalized tree.

    XML-illegal characters are dropped before parsing; ``s`` is not modified.
    """
    toks = _tokenize(sanitize(s))
    if not toks:
        raise ValueError("Empty expression")
    parser = _Parser(toks)
    return normalize(node("row", "", parser.seq(0, len(toks))))


_OPS = (
    set("=<>\u2264\u2265\u2260\u00b1+\u00d7\u00f7^_\u221a\u2192")
    | set(_SUP)
    | set(_SUB)
)
_SOFT = set("-\u2212/*\u00b7")
_SENTENCE_END = ".;:?!"
_JOINED_WORDS = re.compile(r"([A-Za-z]{2,})[-/]([A-Za-z]{2,})")


def _covered(run):
    return all(p in NAMES for p in _split_letters(run))


def _has_prose_word(tok):
    return any(not _covered(r) for r in re.findall(r"[A-Za-z]{2,}", tok))


def _classify(core):
    """Return ``S`` (strong math), ``W`` (weak) or ``P`` (prose)."""
    if not core or re.fullmatch(r"[(\[]\d+(?:\.\d+)?[)\]]", core):
        return "P"
    if re.fullmatch(r"[A-Za-z]+", core):
        return "W" if len(core) == 1 or core in NAMES else "P"
    has_op = any(ch in _OPS for ch in core)
    if _has_prose_word(core) and not has_op:
        return "P"
    if has_op or any(ch.isdigit() or _GREEK.match(ch) for ch in core):
        return "S"
    if any(ch in _SOFT for ch in core):
        for m in _JOINED_WORDS.finditer(core):
            if not (m.group(1) in NAMES or m.group(2) in NAMES):
                return "P"
        return "S"
    return "P"


def _spans(text):
    """Return ``(start, end, tree)`` for math runs in (sanitized) ``text``."""
    toks = [(m.start(), m.end(), m.group()) for m in re.finditer(r"\S+", text)]
    cores = [t[2].rstrip(".,;:?!") for t in toks]
    classes = [_classify(c) for c in cores]
    math = []
    for i, c in enumerate(classes):
        if c == "S":
            math.append(True)
        elif c == "W":
            math.append(
                (i > 0 and classes[i - 1] == "S")
                or (i + 1 < len(classes) and classes[i + 1] == "S")
            )
        else:
            math.append(False)
    result = []
    run = []

    def flush():
        if run:
            a = toks[run[0]][0]
            b = toks[run[-1]][0] + len(cores[run[-1]])
            try:
                tree = parse_text(text[a:b])
            except ValueError:
                tree = None
            if tree is not None and tree[0] not in LEAVES:
                result.append((a, b, tree))
            run.clear()

    for i, is_math in enumerate(math):
        if not is_math:
            flush()
            continue
        run.append(i)
        if toks[i][2][-1:] in tuple(_SENTENCE_END):
            flush()
    flush()
    return result


def segments(text):
    """Return the math runs found inside prose as trees."""
    return [t for _, _, t in _spans(sanitize(text))]


def removed_in_math(text, whole=False):
    """Return illegal ``(index, char)`` pairs whose removal touches math.

    Indexes refer to the raw ``text``. With ``whole`` the entire string is math.
    Otherwise a char counts when it lies inside or next to a math run, because
    removing it can join or split tokens.
    """
    bad = xml_illegal(text)
    if not bad or whole:
        return bad
    spans = _spans(sanitize(text))
    out = []
    for idx, ch in bad:
        pos = idx - sum(1 for j, _ in bad if j < idx)
        if any(a - 1 <= pos <= b for a, b, _ in spans):
            out.append((idx, ch))
    return out


def _evidence_trees(evidence):
    """Return the candidate trees for an evidence string (MathML or text)."""
    if evidence.lstrip().startswith("<math"):
        return [parse_mathml(evidence)]
    trees = segments(evidence)
    try:
        whole = parse_text(evidence)
    except ValueError:
        whole = None
    if whole is not None and whole not in trees:
        trees.append(whole)
    return trees


def compare(evidence, mathml):
    """Compare MathML against evidence text or MathML.

    Returns ``{"match", "evidence", "math", "error"}``. ``evidence`` lists the
    canonical forms of every evidence segment and ``math`` is the canonical form
    of the MathML. ``match`` is None when there is no evidence to compare with
    and False when the MathML is invalid.
    """
    try:
        tree = parse_mathml(mathml)
    except ValueError as e:
        return {"match": False, "evidence": [], "math": None, "error": str(e)}
    result = {"match": None, "evidence": [], "math": canonical(tree), "error": None}
    if not evidence or not evidence.strip():
        return result
    try:
        trees = _evidence_trees(evidence)
    except ValueError as e:
        result.update(match=False, error="Invalid evidence: " + str(e))
        return result
    result["evidence"] = [canonical(t) for t in trees]
    result["match"] = tree in trees
    return result


def compare_text(text, candidate):
    """Compare the math segments of corrected text with those of a candidate."""
    a = [canonical(t) for t in segments(text or "")]
    b = [canonical(t) for t in segments(candidate or "")]
    return {"match": a == b, "evidence": b, "math": a, "error": None}
