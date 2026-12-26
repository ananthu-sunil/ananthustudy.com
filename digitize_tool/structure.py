"""Group classified text lines into sections, questions, parts, options and alternatives.

``group`` is a pure function. It never adds text that is absent from its input:
every output string is built only from input line text, joined with one space.
Pass the lines of one language at a time, in reading order.
"""

import re

from . import scores

QUESTION = re.compile(r"^\s*(?:Q\.?\s*)?(\d{1,3})\s*[.)]\s*(?=\D|$)")
OPTION = re.compile(r"^\s*\(?([A-D])\)\s*")
PART = re.compile(
    r"^\s*(?:\(\s*([a-h]|iv|v?i{1,3}|v)\s*\)|([a-h]|iv|v?i{1,3}|v)\s*[.)])\s+"
    r"|^\s*\(\s*([a-h]|iv|v?i{1,3}|v)\s*\)\s*$"
)
OR = re.compile(r"^\s*OR\s*$")
SCORE = re.compile(r"\s*([(\[]\s*[^()\[\]]{1,12}?\s*[)\]])\s*$")
ROMAN = {"i": 1, "ii": 2, "iii": 3, "iv": 4, "v": 5, "vi": 6, "vii": 7, "viii": 8}


def _index(label):
    """Ordinal of a part or option label: a/A -> 1, ii -> 2."""
    if label.lower() in ROMAN and label.lower() not in "abcdefgh":
        return ROMAN[label.lower()]
    return ord(label.lower()) - 96


def _node(kind, line, i, text, **extra):
    node = {
        "kind": kind,
        "lang": line.get("lang", "en"),
        "page": line.get("page"),
        "pages": [line.get("page")],
        "bbox": line.get("bbox"),
        "crop": line.get("crop"),
        "evidence": [],
        "_t": [],
        **extra,
    }
    if line.get("confidence") is not None:
        node["confidence"] = line["confidence"]
    _add(node, line, i, text)
    return node


def _add(node, line, i, text):
    """Append one source line to a node, stripping a trailing printed score."""
    if text:
        node["_t"].append(text)
    page = line.get("page")
    if page not in node["pages"]:
        node["pages"].append(page)
    c = line.get("confidence")
    if c is not None:
        node["confidence"] = min(node.get("confidence", c), c)
    node["evidence"].append(
        {"line": i, "page": page, "bbox": line.get("bbox"), "crop": line.get("crop")}
    )


def _score(node, line, i, text):
    """Split a trailing score off ``text`` onto ``node`` when it is valid and unused."""
    m = SCORE.search(text)
    if m and "score" not in node and scores.parse(m[1]) is not None:
        node["score"] = re.sub(r"\s+", " ", m[1])
        text = text[: m.start()].rstrip()
    _add(node, line, i, text)


def _finish(node):
    node["text"] = " ".join(t for t in node.pop("_t") if t).strip()
    for child in node.get("parts", []):
        _finish(child)
    for field in ("options", "alternatives"):
        for child in node.get(field, []):
            _finish(child)
    parts = node.get("parts")
    if parts and _options_run(parts):
        node["options"] = parts
        node.pop("parts")
    for field in ("parts", "options"):
        items = node.get(field)
        if items:
            node["expected_" + field] = max(
                len(items), max(_index(x["label"]) for x in items)
            )
    return node


def _options_run(parts):
    """Lowercase (a)-(d) entries with no scores or children form a choice list."""
    labels = [p["label"] for p in parts]
    return (
        len(parts) >= 3
        and all(len(x) == 1 and x in "abcd" for x in labels)
        and labels == sorted(set(labels))
        and not any("score" in p or p.get("parts") for p in parts)
    )


def group(lines):
    """Return section and question blocks built from ordered ``lines``.

    Each line is a dict with ``text``, ``page``, ``bbox`` and optionally ``lang``,
    ``kind`` (``section``, ``line`` or ``mark``), ``confidence`` and ``crop``.
    """
    blocks = []
    sec = q = target = scope = None
    pending_or = False

    def close():
        nonlocal sec, q, target, scope, pending_or
        if sec:
            sec["text"] = " ".join(t for t in sec.pop("_t") if t).strip()
        if q:
            _finish(q)
        sec = q = target = scope = None
        pending_or = False

    for i, line in enumerate(lines):
        text = (line.get("text") or "").strip()
        if line.get("kind") == "mark" or not text:
            continue
        if line.get("kind") == "section":
            close()
            sec = _node("section", line, i, text)
            blocks.append(sec)
            continue
        if q and OR.match(text):
            pending_or = True
            q["evidence"].append(
                {"line": i, "page": line.get("page"), "bbox": line.get("bbox")}
            )
            continue
        m = QUESTION.match(text)
        if m and q and int(m[1]) < q["number"] and ")" in m[0]:
            # "1)" below an open higher question is a misread roman label such
            # as "i)", not a new question. Keep the line as continuation text.
            m = None
        if m:
            number, rest = int(m[1]), text[m.end() :]
            if pending_or and q and number == q["number"]:
                target = scope = _node("alternative", line, i, "")
                q.setdefault("alternatives", []).append(target)
                pending_or = False
                _score(target, line, i, rest)
                continue
            close()
            q = target = scope = _node("question", line, i, "", number=number)
            blocks.append(q)
            _score(q, line, i, rest)
            continue
        if q is None:
            if sec:
                _add(sec, line, i, text)
            else:
                blocks.append(_finish(_node("line", line, i, text)))
            continue
        if pending_or:
            target = scope = _node("alternative", line, i, "")
            q.setdefault("alternatives", []).append(target)
            pending_or = False
            _score(target, line, i, text)
            continue
        o = OPTION.match(text)
        p = None if o else PART.match(text)
        if o:
            target = _node("option", line, i, "", label=o[1])
            scope.setdefault("options", []).append(target)
            _score(target, line, i, text[o.end() :])
        elif p:
            label = next(g for g in p.groups() if g)
            host = scope
            top = scope.get("parts", [])
            if (
                label in ROMAN
                and label not in tuple("abcdefgh")
                and top
                and top[-1]["label"] in tuple("abcdefgh")
            ):
                host = top[-1]
            target = _node("part", line, i, "", label=label)
            host.setdefault("parts", []).append(target)
            _score(target, line, i, text[p.end() :])
        else:
            _score(target, line, i, text)
    close()
    return blocks
