import hashlib
import json
import re

from content_tool.inspection import inspect
from content_tool.inventory import atomic, encode

from .extract import ML, RISK, digest
from .render import CSS, MASTER, asset


def write(w, name, obj):
    atomic(w / (name + ".json"), encode(obj))


def load(w, name):
    return json.loads((w / (name + ".json")).read_text("utf8"))


def walk(obj):
    if isinstance(obj, dict):
        yield obj
        for v in obj.values():
            yield from walk(v)
    elif isinstance(obj, list):
        for v in obj:
            yield from walk(v)


def fingerprint(doc, w):
    files = {
        q["asset"]: digest(asset(w, q["asset"]))
        for q in walk([doc["blocks"], doc["rights"]])
        if q.get("asset")
    }
    if key := doc["rights"].get("mark_asset"):
        files[key] = digest(asset(w, key))
    return hashlib.sha256(encode([doc, files, MASTER, CSS])).hexdigest()


def verify(w, pdf):
    d = load(w, "document")
    if d.get("schema") != 1:
        raise ValueError("Unknown schema")
    src = d["source"]
    key = src.get("checksum", "synthetic")
    errors = []
    review = []
    math = []
    paired = {}
    ml = []

    def issue(priority, reason, block, index, value):
        review.append(
            {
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
        if not d.get("cover_checked"):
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
    for lang in d["languages"]:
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
        nodes = list(walk(q))
        text = " ".join(
            str(n.get("text", ""))
            + " "
            + n.get("math", "")
            + " "
            + str(n.get("table", ""))
            for n in nodes
        ).strip()
        if re.search("[\ue000-\uf8ff\ufffd]", text):
            errors.append(f"encoding {i}")
        bad = [
            n
            for n in nodes
            if n.get("unresolved")
            or (n.get("kind") in ["equation", "passage"] and n.get("asset"))
        ]
        if any(
            n.get("kind") in ["figure", "diagram", "graph"] and not n.get("asset")
            for n in nodes
        ):
            errors.append(f"missing figure {i}")
        if any(
            n.get("table")
            and (
                len({len(row) for row in n["table"]}) != 1
                or any(not row for row in n["table"])
            )
            for n in nodes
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
        if not text and not any(n.get("asset") for n in nodes):
            errors.append(f"empty {i}")
        if q["lang"] == "ml":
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
            or any("asset" in n or "math" in n or "table" in n for n in nodes)
        )
        if risky:
            math.append(
                {
                    "index": i,
                    "question": q.get("number"),
                    "page": q.get("page"),
                    "tokens": tokens,
                    "assets": [n["asset"] for n in nodes if n.get("asset")],
                    "fallback": [n["asset"] for n in bad if n.get("asset")],
                    "crop": q.get("crop"),
                    "status": q.get("status", "pending"),
                }
            )
        if q.get("number"):
            paired.setdefault(q["number"], {})[q["lang"]] = tokens
        if bad or q.get("status") != "checked":
            level = (
                "P2"
                if q["lang"] == "ml" and not risky and q["kind"] != "section"
                else "P0"
            )
            issue(
                level,
                "Resolve image fallback"
                if bad
                else "Check notation, scores, labels and units"
                if risky
                else "Check wording and completeness",
                q,
                i,
                q,
            )
    differences = {
        n: pair
        for n, pair in paired.items()
        if len({tuple(v) for v in pair.values()}) > 1
    }
    if differences and not d.get("pairing_checked"):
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
        {"blocks": math, "differences": differences, "verified": signed},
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
