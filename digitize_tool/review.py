import hashlib
import json
import re
from collections import Counter
from fractions import Fraction

from content_tool.inspection import inspect
from content_tool.inventory import atomic, encode

from . import mathexpr, scores
from . import report as report_html
from .config import guard, migrate
from .extract import ML, RISK, digest
from .pathsafe import is_link
from .render import CSS, MASTER, asset


def write(w, name, obj):
    atomic(w / (name + ".json"), encode(obj))


def load(w, name):
    data = json.loads((w / (name + ".json")).read_text("utf8"))
    return migrate(data) if name == "document" else data


def walk(obj):
    if isinstance(obj, dict):
        yield obj
        for v in obj.values():
            yield from walk(v)
    elif isinstance(obj, list):
        for v in obj:
            yield from walk(v)


def paths(obj, path=()):
    """Yield (path, dict) for every dict inside a block, parents first."""
    if isinstance(obj, dict):
        yield list(path), obj
        for k, v in obj.items():
            yield from paths(v, path + (k,))
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            yield from paths(v, path + (i,))


def nodes(block):
    """Yield (path, node) for a block and every nested dict, parents first.

    Covers parts, subparts, children, options, alternatives, figures and
    equations at any depth.
    """
    return paths(block)


PATCH_FIELDS = frozenset(
    {
        "text",
        "math",
        "asset",
        "table",
        "parts",
        "options",
        "score",
        "number",
        "kind",
        "unresolved",
        "printed_number",
    }
)


def _stale():
    return ValueError("Stale or invalid correction")


def locate(block, path):
    """Return the node at ``path`` (keys and list indexes) inside ``block``."""
    node = block
    for step in path if isinstance(path, list) else [None]:
        key_ok = isinstance(node, dict) and isinstance(step, str) and step in node
        pos_ok = (
            isinstance(node, list)
            and isinstance(step, int)
            and not isinstance(step, bool)
            and 0 <= step < len(node)
        )
        if not (key_ok or pos_ok):
            raise _stale()
        node = node[step]
    if not isinstance(node, dict):
        raise _stale()
    return node


def apply_corrections(doc, changes, w):
    """Apply operator corrections to ``doc`` in place; return the item count.

    Each entry names a node by ``index`` and ``path``. It is refused when the
    source id, ``value`` or ``digest`` no longer matches the current node, so a
    stale review copy never overwrites newer work. The patch is applied first.
    ``"confirm": true`` then sets ``checked`` to the node's new content digest.
    Patches cannot set ``checked`` or ``status``. A patched node loses any old
    ``checked`` value, and any edit changes the digest of every ancestor too.
    """
    key = doc["source"].get("checksum", "synthetic")
    seen = set()
    count = 0
    for r in changes:
        patch = r.get("corrected")
        confirm = r.get("confirm", False)
        if confirm not in (True, False):
            raise ValueError("confirm must be true or false")
        if patch is None and not confirm:
            continue
        index = r.get("index")
        path = r.get("path", [])
        if (
            not isinstance(index, int)
            or isinstance(index, bool)
            or not 0 <= index < len(doc["blocks"])
            or r.get("id") != key
        ):
            raise ValueError("Stale or invalid correction")
        node = locate(doc["blocks"][index], path)
        current = content_digest(node, w)
        if (
            (index, tuple(path)) in seen
            or not isinstance(r.get("digest"), str)
            or r["digest"] != current
            or node != r.get("value")
        ):
            raise ValueError("Stale or invalid correction")
        seen.add((index, tuple(path)))
        if patch is not None:
            if not isinstance(patch, dict) or set(patch) - PATCH_FIELDS:
                raise ValueError("Use a block correction object")
            node.update(patch)
            node.pop("checked", None)
        if confirm:
            node["checked"] = content_digest(node, w)
        count += 1
    return count


def _file_digest(w, key):
    if not re.fullmatch(r"assets/[A-Za-z0-9_-]+\.png", key):
        return None
    path = w / key
    try:
        if is_link(path) or not path.is_file() or path.stat().st_size > 15000000:
            return None
        return hashlib.sha256(path.read_bytes()).hexdigest()
    except OSError:
        return None


def content_digest(node, w) -> str:
    """SHA-256 over all academic content and source evidence of a node.

    Covers every field of the node and its nested children (text, math,
    math_evidence, candidate, scores, options, parts, alternatives, figure and
    table references, page, bbox) plus the bytes of referenced assets and
    crops. Only ``checked`` is excluded, at every depth, so that confirming a
    child does not reopen its parent while any content edit does.
    """
    files = {}

    def clean(v):
        if isinstance(v, dict):
            out = {}
            for k, x in v.items():
                if k == "checked":
                    continue
                if k in ("asset", "crop") and isinstance(x, str):
                    files[x] = _file_digest(w, x)
                out[str(k)] = clean(x)
            return out
        if isinstance(v, list):
            return [clean(x) for x in v]
        return v

    body = clean(node)
    return hashlib.sha256(encode({"content": body, "files": files})).hexdigest()


def math_checks(i, q, w):
    """Compare math in one block. Returns (machine, human, problems, errors)."""
    machine, human, problems, errors = [], [], [], []
    for path, n in nodes(q):
        if not isinstance(n.get("math"), str) and not (
            isinstance(n.get("text"), str) and isinstance(n.get("candidate"), str)
        ):
            continue
        if isinstance(n.get("math"), str):
            evidence = n.get("math_evidence") or n.get("candidate")
            result = mathexpr.compare(
                evidence if isinstance(evidence, str) else "", n["math"]
            )
            if result["error"] and result["math"] is None:
                errors.append(f"mathml {i}")
        else:
            result = mathexpr.compare_text(n["text"], n["candidate"])
        confirmed = n.get("checked") == content_digest(n, w)
        machine.append(
            {
                "index": i,
                "path": path,
                "match": result["match"],
                "evidence": result["evidence"],
                "math": result["math"],
            }
        )
        human.append({"index": i, "path": path, "confirmed": confirmed})
        if result["match"] is False and result["math"] is not None and not confirmed:
            problems.append((path, n, result))
    return machine, human, problems, errors


def sanitize_findings(q):
    """Find XML-illegal chars dropped from math text while building trees.

    Returns ``[(path, node, field, [(index, char)])]``. The raw fields stay
    untouched; only the trees built from them lose the characters.
    """
    found = []
    for path, n in nodes(q):
        has_math = isinstance(n.get("math"), str)
        has_text = isinstance(n.get("text"), str) and isinstance(
            n.get("candidate"), str
        )
        if not (has_math or has_text):
            continue
        if has_math:
            fields = [("math_evidence", True), ("candidate", True)]
        else:
            fields = [("text", False), ("candidate", False)]
        for field, whole in fields:
            value = n.get(field)
            if not isinstance(value, str) or value.lstrip().startswith("<math"):
                continue
            removed = mathexpr.removed_in_math(value, whole)
            if removed:
                found.append((path, n, field, removed))
    return found


def section_equation_errors(d, active):
    """Compare each printed section equation with its parsed section rule."""
    errors = []
    for lang in active:
        heads = [
            q
            for q in d["blocks"]
            if q.get("lang") == lang and q.get("kind") == "section"
        ]
        for k, sec in enumerate(d["sections"]):
            printed = sec.get("printed")
            if printed is None and k < len(heads):
                printed = heads[k].get("score")
            if printed is None:
                continue
            for e in scores.section_errors(sec, printed):
                errors.append(f"section {k + 1} {lang}: {e}")
    return errors


def numbering_errors(lang, items, expected):
    """Report missing, duplicate and out-of-section question numbers."""
    nums = [q.get("number") for q in items if q.get("kind") == "question"]
    if nums == expected:
        return []
    errors = [lang + " numbering"]
    ints = [n for n in nums if isinstance(n, int) and not isinstance(n, bool)]
    count = Counter(ints)
    allowed = set(expected)
    missing = [n for n in expected if n not in count]
    dup = sorted(n for n, c in count.items() if c > 1)
    outside = sorted(n for n in count if n not in allowed)
    for label, found in (
        ("missing questions", missing),
        ("duplicate questions", dup),
        ("questions outside sections", outside),
    ):
        if found:
            errors.append(f"{lang} {label}: " + ", ".join(map(str, found)))
    if len(ints) != len(nums):
        errors.append(lang + " invalid question number")
    return errors


def _score(n):
    s = n.get("score") if isinstance(n, dict) else None
    return None if s in (None, "") else scores.parse(s)


def score_checks(i, q, sections):
    """Validate scores of one question block.

    Returns ``(errors, unsupported)``; ``unsupported`` lists ``(path, node)``
    pairs whose printed score is not in a supported format.
    """
    errors, unsupported = [], []
    for path, n in nodes(q):
        s = n.get("score")
        if (
            s not in (None, "")
            and scores.parse(s) is None
            and n.get("kind") != "section"
        ):
            unsupported.append((path, n))
    number = q.get("number")
    own = _score(q)
    if q.get("kind") == "question" and isinstance(number, int) and own is not None:
        sec = next(
            (
                s
                for s in sections
                if isinstance(s.get("first"), int)
                and isinstance(s.get("last"), int)
                and s["first"] <= number <= s["last"]
            ),
            None,
        )
        try:
            points = Fraction(str(sec["points"])) if sec else None
        except ValueError:
            points = None
        if points is not None and own != points:
            errors.append(f"score {i}")
    for _, n in nodes(q):
        target = _score(n)
        if target is None:
            continue
        parts = n.get("parts")
        if isinstance(parts, list):
            vals = [_score(p) for p in parts if isinstance(p, dict) and p.get("score")]
            if vals and None not in vals and sum(vals, Fraction(0)) != target:
                errors.append(f"part score {i}")
        alts = n.get("alternatives")
        if isinstance(alts, list) and any(_score(a) != target for a in alts):
            errors.append(f"alternative score {i}")
    return errors, unsupported


def fingerprint(doc, w):
    files = {
        q["asset"]: digest(asset(w, q["asset"]))
        for q in walk([doc["blocks"], doc["rights"]])
        if q.get("asset")
    }
    if key := doc["rights"].get("mark_asset"):
        files[key] = digest(asset(w, key))
    return hashlib.sha256(
        encode([doc, doc.get("question_languages"), files, MASTER, CSS])
    ).hexdigest()


def _minutes(text):
    m = re.search(
        r"(\d+(?:\.\d+)?)\s*(hours?|hrs?|minutes?|mins?)\b", text, re.IGNORECASE
    )
    if not m:
        return None
    return float(m[1]) * (60 if m[2].lower().startswith("h") else 1)


def instruction_conflicts(d):
    """Differences between the printed source instructions and the template or cover."""
    source = " ".join(d.get("source_instructions", {}).get("en", []))
    if not source:
        return []
    found = []
    template = " ".join(MASTER["en"])
    cool = re.compile(r"cool[- ]?off\s*time[^0-9.]{0,40}(\d+)\s*min", re.IGNORECASE)
    a, b = cool.search(source), cool.search(template)
    if a and b and a[1] != b[1]:
        found.append(
            f"Source cool-off time is {a[1]} minutes; template says {b[1]} minutes"
        )
    writing = re.sub(r"cool[- ]?off[^.]*\.?", " ", source, flags=re.IGNORECASE)
    m = re.search(
        r"(?:writing|duration|time)[^0-9.]{0,30}(\d.{0,12})", writing, re.IGNORECASE
    )
    stated, cover = (
        _minutes(m[1]) if m else None,
        _minutes(str(d["meta"].get("duration", ""))),
    )
    if stated and cover and stated != cover:
        found.append(
            f"Source duration is {m[1].strip()}; cover duration is {d['meta'].get('duration')}"
        )
    for sentence in re.split(r"(?<=[.;])\s+", source):
        if not re.search(r"calculator", sentence, re.IGNORECASE):
            continue
        allowed_nonprog = re.search(r"non[- ]?programmable", sentence, re.IGNORECASE)
        if (
            re.search(r"not allowed|prohibited|banned", sentence, re.IGNORECASE)
            and not allowed_nonprog
        ) or re.search(
            r"(?<!non-)(?<!non )programmable calculators? (?:are )?allowed",
            sentence,
            re.IGNORECASE,
        ):
            found.append(
                "Source calculator rule differs from the template, which allows "
                "non-programmable calculators only"
            )
            break
    return found


def verify(w, pdf, langs=None):
    d = load(w, "document")
    if langs is not None:
        guard(d, langs)
    active = d["question_languages"]
    src = d["source"]
    key = src.get("checksum", "synthetic")
    errors = []
    review = []
    math = []
    paired = {}
    ml = []

    machine = []
    human = []

    def issue(priority, reason, block, index, value, **extra):
        review.append(
            {
                **extra,
                "id": key,
                "index": index,
                "question": block.get("number", block.get("question")),
                "page": block.get("page", 1),
                "crop": block.get("crop"),
                "value": value,
                "corrected": None,
                "confidence": block.get("confidence"),
                "priority": priority,
                "reason": reason,
                "status": "pending",
            }
        )

    if src.get("type") != "synthetic":
        if not re.fullmatch("[a-f0-9]{64}", key) or len(d["pages"]) != src["pages"]:
            errors.append("source provenance or page count")
        if not d["rights"].get("attribution") and not d["rights"].get("marks"):
            errors.append("check attribution")
        if d.get("cover_checked") != content_digest(d["meta"], w):
            issue("P1", "Check all cover values and instructions", {}, -1, d["meta"])
    for k in ["class", "year", "subject", "month", "maximum", "duration", "cool"]:
        if not d["meta"].get(k):
            errors.append("missing " + k)
    errors.extend(d.get("conflicts", []))
    for flag in d.get("flags", []):
        if isinstance(flag, dict):
            issue(flag.get("priority", "P0"), flag.get("reason", ""), {}, -1, "")
        else:
            issue("P0", flag, {}, -1, "")
    for reason in instruction_conflicts(d):
        issue("P1", reason, {}, -1, d["meta"])
    expected = []
    valid = []
    for k, sec in enumerate(d["sections"]):
        try:
            a, b, t, p = (sec[x] for x in ["first", "last", "take", "points"])
            ok = all(isinstance(v, int | float) for v in (a, b, t, p))
        except (KeyError, TypeError):
            ok = False
        if not ok:
            errors.append(f"section range {k + 1}")
            continue
        if a != len(expected) + 1:
            errors.append(f"section order {k + 1}")
            continue
        if not (a <= b <= 1000 and 0 < t <= b - a + 1 and p > 0):
            errors.append(f"section range {k + 1}")
            continue
        expected.extend(range(a, b + 1))
        valid.append(sec)
    total = scores.maximum(valid)
    shown = int(total) if total.denominator == 1 else float(total)
    try:
        stated = Fraction(str(d["meta"].get("maximum")))
    except (ValueError, ZeroDivisionError):
        stated = None
    if not expected:
        errors.append("missing sections")
    if stated is None or total != stated:
        errors.append(f"maximum score mismatch: computed {shown}, source {stated}")
    errors.extend(section_equation_errors(d, active))
    if not d["blocks"]:
        errors.append("missing questions")
    if not d["languages"] or len(set(d["languages"])) != len(d["languages"]):
        errors.append("languages")
    for lang in active:
        items = [q for q in d["blocks"] if q["lang"] == lang]
        if not d["instructions"].get(lang):
            errors.append(lang + " instructions missing")
        errors.extend(numbering_errors(lang, items, expected))
        if len([q for q in items if q["kind"] == "section"]) != len(d["sections"]):
            errors.append(lang + " section instructions")
    for i, q in enumerate(d["blocks"]):
        if q["lang"] not in d["languages"]:
            errors.append(f"language {i}")
        if key != "synthetic":
            if not (
                0 < q.get("page", 0) <= src["pages"]
                and q.get("crop")
                and asset(w, q["crop"]).is_file()
            ):
                errors.append(f"bad source {i}")
            box = q.get("bbox", [])
            if (
                len(box) != 4
                or not 0 <= box[0] < box[2] <= 1
                or not 0 <= box[1] < box[3] <= 1
            ):
                errors.append(f"bad bounds {i}")
        m_machine, m_human, m_problems, m_errors = math_checks(i, q, w)
        machine.extend(m_machine)
        human.extend(m_human)
        errors.extend(m_errors)
        for path, n, result in m_problems:
            issue(
                "P0",
                "Mathematics differs from source evidence: "
                + (result["error"] or "check both canonical forms"),
                q,
                i,
                n,
                path=path,
                digest=content_digest(n, w),
                canonical={"evidence": result["evidence"], "math": result["math"]},
            )
        for path, n, field, removed in sanitize_findings(q):
            if n.get("checked") == content_digest(n, w):
                continue
            issue(
                "P0",
                "XML-illegal characters removed from mathematics in "
                + f"{field} at path {path}: "
                + ", ".join(f"U+{ord(c):04X} at offset {j}" for j, c in removed)
                + "; check the source for lost or merged symbols",
                q,
                i,
                n,
                path=path,
                digest=content_digest(n, w),
                removed=[
                    {"offset": j, "code_point": f"U+{ord(c):04X}"} for j, c in removed
                ],
            )
        flat = list(walk(q))
        text = " ".join(
            str(n.get("text", ""))
            + " "
            + n.get("math", "")
            + " "
            + str(n.get("table", ""))
            for n in flat
        ).strip()
        if re.search("[\ue000-\uf8ff\ufffd]", text):
            errors.append(f"encoding {i}")
        bad = [
            n
            for n in flat
            if n.get("unresolved")
            or (n.get("kind") in ["equation", "passage"] and n.get("asset"))
        ]
        if any(
            n.get("kind") in ["figure", "diagram", "graph"] and not n.get("asset")
            for n in flat
        ):
            errors.append(f"missing figure {i}")
        if any(
            n.get("table")
            and (
                len({len(row) for row in n["table"]}) != 1
                or any(not row for row in n["table"])
            )
            for n in flat
        ):
            errors.append(f"table {i}")
        if q["lang"] in active:
            score_errs, unsupported = score_checks(i, q, d["sections"])
            errors.extend(score_errs)
            for path, n in unsupported:
                issue(
                    "P0",
                    "Unsupported score format: " + repr(n.get("score")),
                    q,
                    i,
                    n,
                    path=path,
                    digest=content_digest(n, w),
                )
        for field in ["parts", "options"]:
            if (
                "expected_" + field in q
                and len(q.get(field, [])) != q["expected_" + field]
            ):
                errors.append(f"{field} {i}")
        if not text and not any(n.get("asset") for n in flat):
            errors.append(f"empty {i}")
        if q["lang"] == "ml" and "ml" in active:
            ml.append(
                {
                    "index": i,
                    "question": q.get("number"),
                    "unicode": len(re.findall(ML, text)),
                    "confidence": q.get("confidence"),
                    "fallback": bool(bad),
                }
            )
        tokens = re.findall(
            r"[+−-]?\d+(?:\.\d+)?|[⁰¹²³⁴⁵⁶⁷⁸⁹⁻₀-₉]+|[ωφϕπμθ°=±×÷√]|(?<![’'])\b(?:ms|cm|kg|s|m|Hz|rad|J|N)\b",
            text,
        )
        risky = bool(
            re.search(RISK, text)
            or bad
            or q.get("score")
            or any("asset" in n or "math" in n or "table" in n for n in flat)
        )
        if risky:
            math.append(
                {
                    "index": i,
                    "question": q.get("number"),
                    "page": q.get("page"),
                    "tokens": tokens,
                    "assets": [n["asset"] for n in flat if n.get("asset")],
                    "fallback": [n["asset"] for n in bad if n.get("asset")],
                    "crop": q.get("crop"),
                    "status": "confirmed"
                    if q.get("checked") == content_digest(q, w)
                    else "pending",
                }
            )
        if q.get("number") and q["lang"] in active:
            paired.setdefault(q["number"], {})[q["lang"]] = tokens
        if q["lang"] == "ml" and "ml" not in active:
            continue
        # Unresolved or image-fallback nodes at any depth are never cleared by
        # a confirmation on a parent. Each keeps its own path, digest and source.
        for path, n in nodes(q):
            if any(n is b for b in bad):
                issue(
                    "P0",
                    "Resolve image fallback",
                    {**q, **{k: n[k] for k in ("page", "crop", "bbox") if k in n}},
                    i,
                    n,
                    path=path,
                    digest=content_digest(n, w),
                    candidate=n.get("candidate"),
                )
            elif path and "checked" in n and n["checked"] != content_digest(n, w):
                issue(
                    "P0",
                    "Content changed after confirmation; confirm again",
                    q,
                    i,
                    n,
                    path=path,
                    digest=content_digest(n, w),
                    candidate=n.get("candidate"),
                )
        if q.get("checked") != content_digest(q, w):
            level = (
                "P2"
                if q["lang"] == "ml" and not risky and q["kind"] != "section"
                else "P0"
            )
            issue(
                level,
                "Check notation, scores, labels and units"
                if risky
                else "Check wording and completeness",
                q,
                i,
                q,
                path=[],
                digest=content_digest(q, w),
                candidate=q.get("candidate"),
            )
    differences = {
        n: pair
        for n, pair in paired.items()
        if len(active) > 1 and len({tuple(v) for v in pair.values()}) > 1
    }
    if differences and d.get("pairing_checked") != content_digest(differences, w):
        errors.append("compare bilingual tokens")
    stamp = fingerprint(d, w)
    typo = load(w, "typography") if (w / "typography.json").exists() else {}
    rendered = bool(
        pdf.is_file()
        and typo.get("sha256") == digest(pdf)
        and typo.get("input") == stamp
    )
    if rendered and inspect(pdf)["quality"] == "invalid":
        errors.append("M4 output quarantine")
    review.sort(key=lambda x: x["priority"])
    critical = sum(r["priority"] != "P2" for r in review)
    ready = rendered and not errors and not critical
    confirmation = load(w, "signoff") if (w / "signoff.json").exists() else {}
    signed = bool(
        ready
        and confirmation.get("input") == stamp
        and confirmation.get("reviewer")
        and confirmation.get("output") == typo.get("sha256")
    )
    rights = d["rights"]
    eligible = bool(
        signed
        and key != "synthetic"
        and rights.get("status") == "verified"
        and rights.get("evidence")
        and rights.get("attribution")
    )
    report = {
        "source": key,
        "output": typo.get("sha256") if rendered else None,
        "rendered": rendered,
        "structural_errors": errors,
        "critical": critical,
        "noncritical": len(review) - critical,
        "optional_maximum": shown,
        "questions": len(expected),
        "ready_for_review": ready,
        "academically_verified": signed,
        "rights": rights.get("status", "pending"),
        "ready_for_ingestion": eligible,
        "input": stamp,
        "state": "ready for ingestion"
        if eligible
        else "academically verified"
        if signed
        else "ready for human verification"
        if ready
        else "needs review",
    }
    write(w, "academic", report)
    write(w, "review", review)
    atomic(w / "review.html", report_html.html(review, d, w).encode())
    write(
        w,
        "mathematics",
        {
            "blocks": math,
            "machine": machine,
            "human": human,
            "differences": differences,
            "verified": signed,
        },
    )
    write(
        w,
        "malayalam",
        {
            "items": ml,
            "note": "Confidence describes extraction only. Null means manual transcription or no reliable estimate. Verify meaning against original.",
        },
    )
    return report
