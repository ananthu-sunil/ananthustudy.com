import hashlib
import json
import re

from content_tool.inspection import inspect
from content_tool.inventory import atomic, encode

from . import mathexpr
from .config import guard, migrate
from .extract import ML, RISK, digest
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


def _file_digest(w, key):
    if not re.fullmatch(r"assets/[A-Za-z0-9_-]+\.png", key):
        return None
    path = w / key
    try:
        if path.is_symlink() or not path.is_file() or path.stat().st_size > 15000000:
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
    for reason in d.get("flags", []):
        issue("P0", reason, {}, -1, "")
    expected = []
    total = 0
    for sec in d["sections"]:
        a, b, t, p = (sec[k] for k in ["first", "last", "take", "points"])
        if not (
            a == len(expected) + 1 and a <= b <= 1000 and 0 < t <= b - a + 1 and p > 0
        ):
            errors.append("section range")
            continue
        expected.extend(range(a, b + 1))
        total += p * t
    if not expected or total != d["meta"].get("maximum"):
        errors.append("optional score mismatch or missing sections")
    if not d["blocks"]:
        errors.append("missing questions")
    if not d["languages"] or len(set(d["languages"])) != len(d["languages"]):
        errors.append("languages")
    for lang in active:
        items = [q for q in d["blocks"] if q["lang"] == lang]
        if not d["instructions"].get(lang):
            errors.append(lang + " instructions missing")
        if [q.get("number") for q in items if q["kind"] == "question"] != expected:
            errors.append(lang + " numbering")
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
        if (
            q.get("number")
            and q.get("score")
            and re.fullmatch(r"[0-9+. ½]+", str(q["score"]))
        ):
            points = next(
                (
                    sec["points"]
                    for sec in d["sections"]
                    if sec["first"] <= q["number"] <= sec["last"]
                ),
                None,
            )
            if points != sum(
                float(v.strip().replace("½", "0.5")) for v in str(q["score"]).split("+")
            ):
                errors.append(f"score {i}")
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
        "optional_maximum": total,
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
