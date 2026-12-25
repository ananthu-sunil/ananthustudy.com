"""Bounding boxes use normalized coordinates on the saved, oriented page."""

import calendar
import hashlib
import os
import re
import subprocess
import unicodedata
from collections import defaultdict

import cv2
import fitz
import numpy as np

from content_tool.inspection import inspect
from content_tool.metadata import T, parse

from .config import ocr_languages, parse_languages

ML = r"[\u0d00-\u0d7f]"
RISK = r"\d|[=±×÷√π°μωφΩαβθ∫∑²³⁰-₉→−]|\b(?:kg|cm|Hz|rad|mol|m/s|mV|kPa|J|N)\b"


def digest(p):
    with p.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def tool(args, data):
    try:
        p = subprocess.run(
            ["tesseract", "stdin", "stdout", *args],
            input=data,
            capture_output=True,
            check=False,
            env={**os.environ, "OMP_THREAD_LIMIT": "1"},
            timeout=90,
        )
    except FileNotFoundError as e:
        raise ValueError("Install Tesseract 5 and language packs") from e
    if p.returncode or b"Failed loading language" in p.stderr:
        raise ValueError(p.stderr.decode(errors="replace")[-600:])
    return p.stdout.decode("utf8")


def orient(im):
    rot = 0
    try:
        info = tool(
            ["--psm", "0", "-l", "osd", "--dpi", "200"],
            cv2.imencode(".png", im)[1].tobytes(),
        )
        if float(re.search("Orientation confidence: ([0-9.]+)", info)[1]) > 5:
            rot = int(re.search("Rotate: ([0-9]+)", info)[1])
    except ValueError:
        pass
    im = np.ascontiguousarray(np.rot90(im, -rot // 90))
    h, w = im.shape
    lines = cv2.HoughLinesP(
        cv2.Canny(im, 70, 170), 1, np.pi / 720, 80, minLineLength=w // 5, maxLineGap=14
    )
    angles = (
        []
        if lines is None
        else [
            np.degrees(np.arctan2(d - b, c - a))
            for a, b, c, d in lines.reshape(-1, 4)
            if abs(d - b) < 0.08 * (c - a)
        ]
    )
    angle = float(np.median(angles)) if len(angles) >= 3 else 0
    if abs(angle) > 0.15:
        im = cv2.warpAffine(
            im,
            cv2.getRotationMatrix2D((w / 2, h / 2), angle, 1),
            (w, h),
            borderValue=255,
        )
    return im, rot, angle


def layout(im):
    h, w = im.shape
    # A vertical divider or persistent gutter with print on both sides
    mid = im[h // 6 : 9 * h // 10]
    ink = (mid < 145).mean(axis=0)
    a, b = int(0.43 * w), int(0.57 * w)
    x = a + int(ink[a:b].argmin())
    line = a + int(ink[a:b].argmax())
    segments = cv2.HoughLinesP(
        cv2.Canny(mid, 70, 170),
        1,
        np.pi / 360,
        70,
        minLineLength=h * 0.26,
        maxLineGap=h * 0.04,
    )
    if segments is not None:
        candidates = [
            int((x1 + x2) / 2)
            for x1, y1, x2, y2 in segments.reshape(-1, 4)
            if 0.405 * w < x1 < 0.59 * w
            and abs(x2 - x1) < 0.045 * w
            and abs(y2 - y1) > 0.26 * h
        ]
        if candidates:
            return int(np.median(candidates))
    if ink[line] > 0.4:
        return line
    if (
        ink[max(0, x - w // 100) : x + w // 100].mean() < 0.004
        and min(ink[:a].mean(), ink[b:].mean()) > 0.01
    ):
        return x
    return 0


def tsv(raw, offset, width, height):
    groups = defaultdict(list)
    for row in raw.splitlines():
        f = row.split("\t", 11)
        if len(f) == 12 and f[0] == "5" and f[-1].strip():
            groups[tuple(f[1:5])].append(f)
    for group in groups.values():
        boxes = [list(map(int, f[6:10])) for f in group]
        x = min(a for a, b, c, d in boxes) + offset
        y = min(b for a, b, c, d in boxes)
        r = max(a + c for a, b, c, d in boxes) + offset
        s = max(b + d for a, b, c, d in boxes)
        text = unicodedata.normalize("NFC", " ".join(f[-1] for f in group))
        yield {
            "text": text,
            "bbox": [x / width, y / height, r / width, s / height],
            "confidence": round(sum(float(f[10]) for f in group) / len(group) / 100, 3),
            "adapter": "ocr",
        }


def native(page):
    for b in page.get_text("dict", flags=0, sort=True)["blocks"]:
        for line in b.get("lines", []):
            box = fitz.Rect(line["bbox"]) * page.rotation_matrix
            text = "".join(s["text"] for s in line["spans"]).strip()
            if text:
                yield {
                    "text": unicodedata.normalize("NFC", text),
                    "bbox": [
                        v / size
                        for v, size in zip(box, [page.rect.width, page.rect.height] * 2)
                    ],
                    "confidence": 0.95,
                    "adapter": "native",
                    "spans": [
                        (s["origin"], s["size"], s["text"]) for s in line["spans"]
                    ],
                }


def unreliable(text):
    return len(text) < 35 or bool(re.search("[\ue000-\uf8ff\ufffd]|\\(cid:", text))


def read_page(page, lang, px):
    w, h = page.rect.width, page.rect.height
    scale = px / max(w, h)
    pix = page.get_pixmap(
        matrix=fitz.Matrix(scale, scale), colorspace=fitz.csGRAY, annots=False
    )
    im = np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.height, pix.width)
    lines = list(native(page))
    text = " ".join(x["text"] for x in lines)
    scanned = any(
        (fitz.Rect(i["bbox"]).get_area() > 0.2 * w * h) for i in page.get_image_info()
    )
    rot = angle = 0
    use = scanned or unreliable(text)
    if use:
        im, rot, angle = orient(im)
    split = (
        layout(im)
        if page.number or not re.search("instructions", text, re.IGNORECASE)
        else 0
    )
    h, w = im.shape
    if use:
        lines = []
        for left, right in [(0, split), (split, w)] if split else [(0, w)]:
            region = im[:, left:right]
            raw = tool(
                ["-l", lang, "--psm", "6", "--dpi", "200", "tsv"],
                cv2.imencode(
                    ".png", cv2.normalize(region, None, 0, 255, cv2.NORM_MINMAX)
                )[1].tobytes(),
            )
            lines.extend(tsv(raw, left, w, h))
    elif split:
        lines.sort(key=lambda l: (l["bbox"][0] * w >= split, l["bbox"][1]))
    for l in lines:
        l["column"] = int(bool(split and l["bbox"][0] * w >= split))
    return im, {
        "rotation": rot,
        "deskew": angle,
        "columns": 2 if split else 1,
        "confidence": round(
            sum(x["confidence"] for x in lines) / max(1, len(lines)), 3
        ),
        "lines": lines,
        "adapter": "ocr" if use else "native",
    }


def crop(im, box, w, name):
    h, width = im.shape
    a, b, c, d = [round(v * size) for v, size in zip(box, [width, h, width, h])]
    if not 0 <= a < c <= width or not 0 <= b < d <= h:
        raise ValueError("Invalid crop")
    path = "assets/" + name + ".png"
    if not re.fullmatch("assets/[a-zA-Z0-9_-]+.png", path) or not cv2.imwrite(
        str(w / path), im[b:d, a:c]
    ):
        raise ValueError("Invalid image path")
    return path


def metadata(front, path, m4=None):
    fields = {}
    proof = {}
    conflicts = []

    def add(key, value, source, evidence, confidence):
        if value in ("", None):
            return
        proof.setdefault(key, []).append(
            {
                "value": value,
                "source": source,
                "evidence": evidence,
                "confidence": confidence,
                "review": True,
            }
        )
        if key not in fields:
            fields[key] = value
        elif str(fields[key]).lower() != str(value).lower():
            conflicts.append(key)

    for src, s, conf in [
        ("cover", front, 0.85),
        ("filename", path.stem, 0.5),
        ("folder", path.parent.name, 0.35),
    ]:
        s = s.replace("_", " ")
        # Instruction text mentioning a language is not evidence of subject or medium.
        if src == "cover":
            s = re.split(
                r"general instructions|instructions to candidates",
                s,
                flags=re.IGNORECASE,
            )[0]
        if re.search(r"kerala state", s, re.IGNORECASE):
            add("board", "kerala", src, "Kerala State", conf)
        for key, pattern in {
            "year": r"\b((?:19|20)\d{2})\b",
            "month": r"\b(" + "|".join(calendar.month_name[1:]) + r")\b",
            "maximum": r"maximum\s*[:.\-]?\s*(\d+)",
            "duration": r"(?<!off )\btime\s*[:.\-]?\s*([\d.½ ]+\s*hours?)",
            "cool": r"cool[ -]*off time\s*[:.\-]?\s*(\d+\s*minutes?)",
            "part": r"\bpart\s*[-–—:]*\s*([IVX]+)\b",
            "code": r"\b((?:FY|SY|K)\s*[-–]\s*\d+)\b",
            "exam_title": r"\b(model|second terminal|first terminal|improvement|say)\s+examination",
        }.items():
            m = re.search(pattern, s, re.IGNORECASE)
            if m:
                add(
                    key,
                    int(m[1]) if key in ("year", "maximum") else m[1].strip(),
                    src,
                    m[0],
                    conf,
                )
        for value, regex in [
            ("plus-one", r"first year|plus[ -]one|F\.Y\.|\bFY\s*[-–]\s*\d+"),
            ("plus-two", r"second year|plus[ -]two|S\.Y\.|\bSY\s*[-–]\s*\d+"),
            ("sslc", "sslc"),
        ]:
            if m := re.search(regex, s, re.IGNORECASE):
                add("class", value, src, m[0], conf)
        for field, group in [
            ("subject", "subjects"),
            ("stream", "streams"),
            ("medium", "media"),
        ]:
            for key, label in T[group].items():
                if m := re.search(r"\b" + re.escape(label) + r"\b", s, re.IGNORECASE):
                    add(field, key, src, m[0], conf)
    for src, m in [("inventory", m4 or {}), ("filename", parse(path.name))]:
        for k in (
            "board",
            "class",
            "subject",
            "streams",
            "exam",
            "session",
            "medium",
            "year",
            "publisher",
            "source_url",
            "attribution",
        ):
            add(k, m.get(k), src, k, 0.7)
    if "code" not in fields and (
        m := re.search(r"\b((?:FY|SY|K)\s*[-–]\s*\d+)\b", front, re.IGNORECASE)
    ):
        add("code", m[1], "footer", m[0], 0.7)
    return fields, proof, sorted(set(conflicts))


def section_rule(text):
    """Read the prose, then independently compare any printed score equation."""
    words = [
        "zero",
        "one",
        "two",
        "three",
        "four",
        "five",
        "six",
        "seven",
        "eight",
        "nine",
        "ten",
    ]
    text = re.sub(
        r"\b(" + "|".join(words) + r")\b",
        lambda m: str(words.index(m[1])),
        text.lower(),
    )
    match = re.search(
        r"answer any\s+(\d+)\s+questions?.{0,120}?(\d+)\s+to\s+(\d+).{0,80}?(\d+)\s+scores?",
        text,
    )
    if not match:
        return None, True
    t, a, b, p = map(int, match.groups())
    equation = re.search(r"(\d+)\s*[x×]\s*(\d+)\s*=\s*(\d+)", text[match.end() :])
    mismatch = bool(equation and tuple(map(int, equation.groups())) != (t, p, t * p))
    return {"first": a, "last": b, "points": p, "take": t}, mismatch


def classify(text):
    if re.search(r"join now|downloaded from|https?://|hsslive", text, re.IGNORECASE):
        return "mark"
    if re.search(r"answer (any|all)|ഉത്തരമെഴുതുക", text, re.IGNORECASE):
        return "section"
    if re.match(r"^\d{1,3}[.)]\s*\D", text):
        return "question"
    if re.match(r"^\(?[a-hivx]+[.)]", text, re.IGNORECASE):
        return "part"
    if re.search(
        r"[=±×÷√π°μωφΩαβθ∫∑²³⁰-₉→−]|\d\.\d|\d\s*(?:kg|cm|ms|rad|Hz|m/s)", text
    ):
        return "equation"
    return "line"


def extract(path, w, langs=("en",), px=2400, mb=24, pages=120, m4=None):
    langs = parse_languages(",".join(langs))
    lang = ocr_languages(langs)
    if not 800 <= px <= 4000:
        raise ValueError("Use 800–4000 pixels")
    info = inspect(path, mb, pages)
    if info["quality"] == "invalid":
        raise ValueError("M4 quarantine: " + info["reason"])
    (w / "assets").mkdir(parents=True, exist_ok=True)
    doc = {
        "schema": 2,
        "question_languages": list(langs),
        "source": info | {"filename": path.name},
        "rights": {"status": "pending"},
        "languages": [],
        "blocks": [],
        "sections": [],
        "instructions": {},
        "pages": [],
        "flags": [],
    }
    current = {}
    marks = []
    with fitz.open(path) as pdf:
        for n, p in enumerate(pdf, 1):
            im, page = read_page(p, lang, px)
            doc["pages"].append(page)
            lines = page["lines"]
            if not lines:
                doc["flags"].append(f"No readable text page {n}")
            if n == 1:
                front = "\n".join(l["text"] for l in lines)
                doc["meta"], doc["evidence"], doc["conflicts"] = metadata(
                    front, path, m4
                )
                doc["rights"]["attribution"] = doc["meta"].get("attribution", "")
            for col in range(page["columns"]):
                body = [l for l in lines if l["column"] == col]
                language = (
                    "ml"
                    if sum(len(re.findall(ML, l["text"])) for l in body)
                    > sum(len(re.findall("[a-zA-Z]", l["text"])) for l in body) * 0.55
                    else "en"
                )
                for i, l in enumerate(body):
                    text = re.sub(r"^[|;: ]+(?=\d+[.)])", "", l["text"])
                    kind = classify(text)
                    box = l["bbox"]
                    if kind == "mark":
                        if text not in marks:
                            marks.append(text)
                        continue
                    if box[1] > 0.93 and re.search(r"P\.T\.O|^\d+$|^\w+[-–]\d+", text):
                        continue
                    if n == 1 and kind in ("question", "section"):
                        page["body"] = True
                    if n == 1 and not page.get("body"):
                        if re.search(
                            r"instructions to|നിർദ്ദേശങ്ങൾ", text, re.IGNORECASE
                        ):
                            page["instructions"] = True
                        if page.get("instructions"):
                            doc["instructions"].setdefault(
                                "ml" if re.search(ML, text) else "en", []
                            ).append(text)
                        continue
                    if language not in doc["languages"]:
                        doc["languages"].append(language)
                    item = dict(kind=kind, lang=language, page=n, **l)
                    if kind == "question":
                        match = re.match(r"^(\d+)[.)]\s*", text)
                        current[language] = item["number"] = int(match[1])
                        item["text"] = text[match.end() :]
                    if kind == "section":
                        current.pop(language, None)
                        if language == "en":
                            sec, mismatch = section_rule(
                                " ".join(x["text"] for x in body[i : i + 3])
                            )
                            if sec:
                                doc["sections"].append(sec)
                            if mismatch:
                                doc["flags"].append(f"Check section score on page {n}")
                    item["question"] = current.get(language)
                    item["crop"] = crop(im, box, w, f"p{n}-{col}-{i}")
                    formula = (
                        kind == "equation"
                        or (
                            kind in ("question", "part")
                            and classify(item["text"].lstrip("(abcd) .")) == "equation"
                        )
                        or bool(re.search(r"[=×±⁰-₉√°]|[0-9]\.[0-9]", item["text"]))
                        and kind != "section"
                    )
                    if formula or (language == "ml" and l["confidence"] < 0.45):
                        item.update(
                            candidate=text,
                            printed_number=kind == "question",
                            unresolved=True,
                            text="",
                            asset=item["crop"],
                            width=(box[2] - box[0]) * 450,
                            reason="unresolved equation"
                            if formula
                            else "uncertain Malayalam",
                        )
                    doc["blocks"].append(item)
            # Retain bordered figures and tables for alignment with adjacent questions.
            mask = cv2.threshold(im, 160, 255, cv2.THRESH_BINARY_INV)[1]
            for contour in cv2.findContours(
                mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE
            )[0]:
                x, y, a, b = cv2.boundingRect(contour)
                height, width = im.shape
                if (
                    n > 1
                    and 0.13 * width < a < 0.94 * width
                    and 0.055 * height < b < 0.55 * height
                ):
                    box = [x / width, y / height, (x + a) / width, (y + b) / height]
                    found = page.setdefault("figures", [])
                    prior = next(
                        (
                            r
                            for r in reversed(doc["blocks"])
                            if r["page"] == n
                            and r["bbox"][1] < box[1]
                            and r.get("question")
                        ),
                        None,
                    )
                    found.append(
                        {
                            "question": prior and prior["question"],
                            "bbox": box,
                            "asset": crop(im, box, w, f"figure-{n}-{len(found)}"),
                        }
                    )
                    doc["flags"].append(f"Assign figure or table on page {n}")
    if len(doc["languages"]) > 1:
        # Language is distinct from M4 medium.
        doc["evidence"]["languages"] = [
            {"value": doc["languages"], "source": "body scripts", "review": True}
        ]
    # Adjacent options and subparts retain each source crop and confidence.
    blocks = []
    for item in doc["blocks"]:
        if (
            item["kind"] == "part"
            and blocks
            and blocks[-1]["kind"] == "question"
            and blocks[-1]["lang"] == item["lang"]
            and blocks[-1].get("number") == item.get("question")
        ):
            blocks[-1].setdefault("parts", []).append(item)
            blocks[-1]["expected_parts"] = len(blocks[-1]["parts"])
        else:
            blocks.append(item)
    doc["blocks"] = blocks
    doc["rights"]["marks"] = " · ".join(marks)
    if not doc["rights"]["marks"]:
        doc["flags"].append("Check source notices")
    if digest(path) != info["checksum"]:
        raise ValueError("Source changed")
    return doc
