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

from . import figures, tables
from .config import ocr_languages, parse_languages
from .mathexpr import canonical, parse_text, segments
from .structure import group as group_lines

ML = r"[\u0d00-\u0d7f]"
RISK = r"\d|[=Â±Ã—Ã·âˆšÏ€Â°Î¼Ï‰Ï†Î©Î±Î²Î¸âˆ«âˆ‘Â²Â³â°-â‚‰â†’âˆ’]|\b(?:kg|cm|Hz|rad|mol|m/s|mV|kPa|J|N)\b"


def script(text):
    """Return ``ml``, ``en`` or ``neutral`` from letter counts alone.

    A string with at most three letters of each script is neutral (numbers,
    symbols, short math). Otherwise the script with more letters wins.
    """
    m = len(re.findall(ML, text))
    e = len(re.findall("[a-zA-Z]", text))
    if m > 3 and m > e:
        return "ml"
    if e > 3:
        return "en"
    return "neutral"


def region_language(lines):
    """Majority script of a column or page. Neutral lines carry no weight."""
    m = sum(len(re.findall(ML, l["text"])) for l in lines)
    e = sum(len(re.findall("[a-zA-Z]", l["text"])) for l in lines)
    return "ml" if m > e * 0.55 and m > 0 else "en"


STOP = frozenset(
    [
        "the",
        "of",
        "is",
        "a",
        "an",
        "and",
        "to",
        "in",
        "if",
        "what",
        "with",
        "at",
        "by",
        "for",
        "its",
        "are",
        "from",
        "that",
        "as",
        "on",
        "be",
        "this",
        "which",
        "it",
        "or",
        "two",
        "one",
        "each",
        "find",
    ]
)


def _evidence(lines):
    """Mean OCR confidence and English function-word rate of a column."""
    words = re.findall("[A-Za-z]+", " ".join(l["text"] for l in lines))
    conf = sum(l["confidence"] for l in lines) / len(lines) if lines else 0.0
    return conf, sum(w.lower() in STOP for w in words) / max(1, len(words)), len(words)


def latin_noise_columns(columns):
    """Columns of Malayalam that English-only OCR read as Latin noise.

    In ``en`` mode the OCR has no Malayalam model, so a Malayalam column comes
    back as low-confidence Latin letters that ``script`` calls English. A column
    is flagged only when it has enough text, reads poorly with almost no English
    function words, and a sibling column on the same page reads clearly as
    English, so a merely poor English scan is never discarded.
    """
    stats = {c: _evidence(v) for c, v in columns.items()}
    clear = {c for c, (q, r, n) in stats.items() if q >= 0.6 and r >= 0.25 and n >= 8}
    # Equation-heavy Malayalam columns keep a few function words; compare with
    # the clear sibling instead of using the absolute rate alone.
    best = max((stats[c][1] for c in clear), default=0.0)
    return {
        c
        for c, (q, r, n) in stats.items()
        if clear - {c} and n >= 8 and q < 0.5 and (r < 0.15 or r < 0.5 * best)
    }


def latin_noise_page(lines):
    """A single-column page of Malayalam that English-only OCR read as noise.

    Same evidence as ``latin_noise_columns`` without a sibling column: enough
    words, low confidence and almost no English function words. Used on pages
    after the cover when Malayalam questions are not requested.
    """
    q, r, n = _evidence(lines)
    return n >= 8 and q < 0.5 and r < 0.15


def clean_number(text):
    """Repair OCR noise around a leading question number.

    Drops stray marks before the number (``|``, ``;``, replacement characters)
    and reads ``13, Text`` as ``13. Text``. Only the numbering is touched.
    """
    text = re.sub(r"^[^\w(]+(?=\d{1,3}\s*[.),])", "", text)
    return re.sub(r"^(\d{1,3}),\s+(?=[A-Za-z(])", r"\1. ", text)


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
    return broken_divider(im)


def broken_divider(im):
    """Locate a faint or dashed vertical rule that Hough detection missed.

    Dilating joins small breaks. A column qualifies when its longest vertical run
    covers at least a fifth of the page height, which running text never does.
    """
    h, w = im.shape
    lo, hi = int(0.40 * w), int(0.60 * w)
    dark = cv2.dilate((im[:, lo:hi] < 145).astype(np.uint8), np.ones((9, 3), np.uint8))
    run = np.zeros(dark.shape[1], int)
    best = run.copy()
    for row in dark:
        run = (run + 1) * row
        best = np.maximum(best, run)
    x = int(best.argmax())
    return lo + x if best[x] >= 0.2 * h else 0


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
        "split": split / w if split else 0,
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
            "duration": r"(?<!off )\btime\s*[:.\-]?\s*([\d.Â½ ]+\s*hours?)",
            "cool": r"cool[ -]*off time\s*[:.\-]?\s*(\d+\s*minutes?)",
            "part": r"\bpart\s*[-â€“â€”:]*\s*([IVX]+)\b",
            "code": r"\b((?:FY|SY|K)\s*[-â€“]\s*\d+)\b",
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
            ("plus-one", r"first year|plus[ -]one|F\.Y\.|\bFY\s*[-â€“]\s*\d+"),
            ("plus-two", r"second year|plus[ -]two|S\.Y\.|\bSY\s*[-â€“]\s*\d+"),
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
        m := re.search(r"\b((?:FY|SY|K)\s*[-â€“]\s*\d+)\b", front, re.IGNORECASE)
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
    equation = re.search(r"(\d+)\s*[xÃ—]\s*(\d+)\s*=\s*(\d+)", text[match.end() :])
    mismatch = bool(equation and tuple(map(int, equation.groups())) != (t, p, t * p))
    return {"first": a, "last": b, "points": p, "take": t}, mismatch


def reread_section(im, box):
    """Re-read a section heading whose rule did not parse.

    A single misread digit (for example the number of questions to answer)
    hides the whole section. Re-run OCR on the heading line at other scales
    and keep the first reading that parses. Returns ``(None, True)`` if none do.
    """
    h, width = im.shape
    x0, y0, x1, y1 = [round(v * size) for v, size in zip(box, [width, h, width, h])]
    pad = max(2, (y1 - y0) // 4)
    line = im[max(0, y0 - pad) : y1 + pad, max(0, x0 - pad) : x1 + pad]
    if line.size == 0:
        return None, True
    for scale, psm in ((1.5, "7"), (2, "7"), (1.5, "6"), (2, "6")):
        big = cv2.resize(line, None, fx=scale, fy=scale, interpolation=cv2.INTER_CUBIC)
        try:
            text = tool(
                ["-l", "eng", "--psm", psm, "--dpi", "200"],
                cv2.imencode(".png", big)[1].tobytes(),
            )
        except ValueError:
            return None, True
        sec, mismatch = section_rule(text)
        if sec:
            return sec, mismatch
    return None, True


def classify(text):
    if re.search(r"join now|downloaded from|https?://|hsslive", text, re.IGNORECASE):
        return "mark"
    if re.search(
        r"answer (any|all)|à´‰à´¤àµà´¤à´°à´®àµ†à´´àµà´¤àµà´•", text, re.IGNORECASE
    ):
        return "section"
    if re.match(r"^\d{1,3}[.)]\s*\D", text):
        return "question"
    if re.match(r"^\(?[a-hivx]+[.)]", text, re.IGNORECASE):
        return "part"
    if re.search(
        r"[=Â±Ã—Ã·âˆšÏ€Â°Î¼Ï‰Ï†Î©Î±Î²Î¸âˆ«âˆ‘Â²Â³â°-â‚‰â†’âˆ’]|\d\.\d|\d\s*(?:kg|cm|ms|rad|Hz|m/s)",
        text,
    ):
        return "equation"
    return "line"


def is_formula(text):
    return classify(text) == "equation" or bool(
        re.search(r"[=×±⁰-₉√°]|[0-9]\.[0-9]", text)
    )


def canonical_set(text):
    """Canonical forms of the math in ``text``; empty when none parses."""
    try:
        found = segments(text) or [parse_text(text)]
    except ValueError:
        return set()
    return {canonical(t) for t in found}


def merge_shared(doc, shared, w):
    """Attach shared math candidates to their English question.

    A candidate is dropped (and its crop removed) when every canonical segment
    already appears in an English block of the same question.
    """
    for cand in shared:
        have = set()
        last = None
        for i, b in enumerate(doc["blocks"]):
            if (
                b["lang"] == "en"
                and (b.get("question") or b.get("number")) == cand["question"]
            ):
                last = i
                for key in ("candidate", "text"):
                    have |= canonical_set(b.get(key) or "")
                for part in (
                    x
                    for f in ("parts", "options", "alternatives")
                    for x in b.get(f, [])
                ):
                    have |= canonical_set(part.get("candidate") or part.get("text", ""))
        mine = canonical_set(cand["candidate"])
        if mine and mine <= have:
            (w / cand["crop"]).unlink(missing_ok=True)
        elif last is None:
            doc["blocks"].append(cand)
        else:
            doc["blocks"].insert(last + 1, cand)


def hit(a, b):
    """True when two normalized boxes overlap with positive area."""
    return a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3]


def finalize(node, lines, images, w, doc, number):
    """Set question numbers and unresolved state on a grouped node and its children."""
    if node["kind"] == "question":
        number = node["number"]
    node["question"] = None if node["kind"] == "section" else number
    if node["kind"] != "section":
        # A line can be recorded twice (node start, then score split).
        used = sorted({e["line"] for e in node["evidence"] if "crop" in e})
        own = [lines[i] for i in used]
        formula = any(x.get("formula") for x in own)
        low = node["lang"] == "ml" and node.get("confidence", 1) < 0.45
        if formula or low:
            hot = [x for x in own if x.get("formula") or x.get("low")]
            page = node["page"] if node["page"] in images else hot[0]["page"]
            boxes = [x["bbox"] for x in own if x["page"] == page]
            box = [
                min(b[0] for b in boxes),
                min(b[1] for b in boxes),
                max(b[2] for b in boxes),
                max(b[3] for b in boxes),
            ]
            if any(x["page"] != page for x in own):
                doc["flags"].append(
                    f"Check unresolved question {number}: text continues on another page"
                )
            name = crop(images[page], box, w, f"u{page}-{own[0]['seq']}")
            node.update(
                candidate=" ".join(x["text"] for x in own),
                printed_number=node["kind"] == "question",
                unresolved=True,
                text="",
                asset=name,
                crop=name,
                bbox=box,
                page=page,
                width=(box[2] - box[0]) * 450,
                reason="unresolved equation" if formula else "uncertain Malayalam",
            )
    for field in ("parts", "options", "alternatives"):
        for child in node.get(field, []):
            finalize(child, lines, images, w, doc, number)


def extract(path, w, langs=("en",), px=2400, mb=24, pages=120, m4=None):
    langs = parse_languages(",".join(langs))
    lang = ocr_languages(langs)
    if not 800 <= px <= 4000:
        raise ValueError("Use 800â€“4000 pixels")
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
    shared = []
    anchors = []
    regions = {}
    kept = []
    images = {}
    if digest(path) != info["checksum"]:
        raise ValueError("Source changed")
    with fitz.open(path) as pdf:
        for n, p in enumerate(pdf, 1):
            im, page = read_page(p, lang, px)
            doc["pages"].append(page)
            lines = page["lines"]
            page_marks = []
            page_text = []
            if not lines:
                doc["flags"].append(f"No readable text page {n}")
            if n == 1:
                front = "\n".join(l["text"] for l in lines)
                doc["meta"], doc["evidence"], doc["conflicts"] = metadata(
                    front, path, m4
                )
                doc["rights"]["attribution"] = doc["meta"].get("attribution", "")
            noise = (
                latin_noise_columns(
                    {
                        c: [l for l in lines if l["column"] == c]
                        for c in range(page["columns"])
                    }
                )
                if "ml" not in langs and page["columns"] > 1
                else {0}
                if "ml" not in langs and n > 1 and latin_noise_page(lines)
                else set()
            )
            for col in sorted(noise):
                doc["flags"].append(
                    f"Page {n} column {col + 1} read as non-English text and excluded"
                )
            for col in range(page["columns"]):
                body = [l for l in lines if l["column"] == col]
                region = "ml" if col in noise else region_language(body)
                regions[n, col] = region
                for i, l in enumerate(body):
                    text = clean_number(l["text"])
                    kind = classify(text)
                    box = l["bbox"]
                    if kind == "mark":
                        if text not in marks:
                            marks.append(text)
                        page_marks.append(box)
                        continue
                    if box[1] > 0.93 and re.search(
                        r"P\.T\.O|^\d+$|^\w+[-â€“]\d+", text
                    ):
                        continue
                    if n == 1 and kind in ("question", "section"):
                        page["body"] = True
                    if n == 1 and not page.get("body"):
                        if re.search(
                            r"instructions to|à´¨à´¿àµ¼à´¦àµà´¦àµ‡à´¶à´™àµà´™àµ¾",
                            text,
                            re.IGNORECASE,
                        ):
                            page["instructions"] = True
                        if page.get("instructions"):
                            doc["instructions"].setdefault(
                                "ml" if re.search(ML, text) else "en", []
                            ).append(text)
                        continue
                    page_text.append(box)
                    own = script(text)
                    language = (
                        "ml" if col in noise else region if own == "neutral" else own
                    )
                    if language not in langs:
                        # Excluded text still tracks the region's question number.
                        if kind == "question":
                            current[language] = int(re.match(r"^(\d+)", text)[1])
                            anchors.append((n, col, box[1], current[language]))
                        elif kind == "section":
                            current.pop(language, None)
                        elif (
                            own == "neutral"
                            and current.get(language)
                            and (kind == "equation" or is_formula(text))
                        ):
                            name = crop(im, box, w, f"s{n}-{col}-{i}")
                            shared.append(
                                dict(
                                    l,
                                    kind="equation",
                                    lang="en",
                                    page=n,
                                    question=current[language],
                                    shared=True,
                                    crop=name,
                                    asset=name,
                                    width=(box[2] - box[0]) * 450,
                                    candidate=text,
                                    unresolved=True,
                                    text="",
                                    reason="shared math candidate",
                                )
                            )
                        continue
                    if language not in doc["languages"]:
                        doc["languages"].append(language)
                    item = dict(
                        l,
                        text=text,
                        kind="section" if kind == "section" else "line",
                        cls=kind,
                        lang=language,
                        page=n,
                    )
                    stripped = text
                    if kind == "question":
                        match = re.match(r"^(\d+)[.)]\s*", text)
                        current[language] = int(match[1])
                        stripped = text[match.end() :]
                    if kind == "section":
                        current.pop(language, None)
                        if language == "en":
                            sec, mismatch = section_rule(
                                " ".join(x["text"] for x in body[i : i + 3])
                            )
                            if not sec:
                                sec, mismatch = reread_section(im, box)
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
                            and classify(stripped.lstrip("(abcd) .")) == "equation"
                        )
                        or bool(re.search(r"[=Ã—Â±â°-â‚‰âˆšÂ°]|[0-9]\.[0-9]", stripped))
                        and kind != "section"
                    )
                    item["formula"] = formula
                    item["low"] = language == "ml" and l["confidence"] < 0.45
                    item["seq"] = len(kept)
                    if formula or item["low"]:
                        images[n] = im
                    kept.append(item)
            for m in page_marks:
                if any(hit(m, b) for b in page_text):
                    doc["flags"].append(
                        {
                            "priority": "P1",
                            "reason": f"Source marking overlaps academic text on page {n}",
                        }
                    )
                    break
            tables.collect(
                page, im, n, kept, lambda b, k, i=im: crop(i, b, w, k), doc["flags"]
            )
            # Unbordered figures: blank text, close, connected components.
            figures.place(
                im, n, page, kept, regions, anchors, langs, page_marks, doc, w, crop
            )
    if len(doc["languages"]) > 1:
        # Language is distinct from M4 medium.
        doc["evidence"]["languages"] = [
            {"value": doc["languages"], "source": "body scripts", "review": True}
        ]
    # Group each language's lines separately, then restore reading order.
    ordered = []
    for language in doc["languages"]:
        seq = [x for x in kept if x["lang"] == language]
        for node in group_lines(seq):
            first = seq[node["evidence"][0]["line"]]["seq"]
            ordered.append((first, node))
            finalize(node, seq, images, w, doc, None)
    doc["blocks"] = [node for _, node in sorted(ordered, key=lambda t: t[0])]
    figures.attach(doc, langs)
    doc["source_instructions"] = {k: list(v) for k, v in doc["instructions"].items()}
    merge_shared(doc, shared, w)
    doc["rights"]["marks"] = " Â· ".join(marks)
    if not doc["rights"]["marks"]:
        doc["flags"].append("Check source notices")
    if digest(path) != info["checksum"]:
        raise ValueError("Source changed")
    return doc
