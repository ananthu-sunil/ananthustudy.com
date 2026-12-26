import re
import subprocess

import fitz
import numpy as np

from .native import candidates, match
from .pathsafe import key
from .raster import isolated
from .validate import bounds, pixels


def normalized(page, box):
    w, h = page.cropbox.width, page.cropbox.height
    return [min(1, max(0, x / d)) for x, d in zip(box, [w, h, w, h])]


def diagonal(im):
    """Faint ink arranged along a sloping band. Never edit from this signal."""
    gray = im.mean(axis=2)
    y, x = np.nonzero((gray > 145) & (gray < 239))
    h, w = gray.shape
    if len(y) < 0.0004 * h * w or len(y) > 0.15 * h * w:
        return None
    if np.ptp(x) < 0.2 * w or np.ptp(y) < 0.2 * h:
        return None
    if abs(np.corrcoef(x, y)[0, 1]) > 0.7:
        return [
            float(x.min() / w),
            float(y.min() / h),
            float((x.max() + 1) / w),
            float((y.max() + 1) / h),
        ]
    return None


def hints(page, base, profile):
    if page.get_images() and (rect := diagonal(base)):
        yield "faint diagonal overlap", rect, 0.55
    for span in page.get_texttrace():
        text = "".join(chr(c[0]) for c in span["chars"])
        if (
            match(text, profile["terms"])
            or (span["opacity"] < 0.65 or span["type"] == 1)
            and abs(span["dir"][1]) > 0.1
        ):
            yield (
                "angled/outlined text"
                if abs(span["dir"][1]) > 0.1
                else "banner or reference",
                normalized(page, span["bbox"]),
                0.9,
            )
    for draw in page.get_drawings():
        if min(draw.get("fill_opacity") or 1, draw.get("stroke_opacity") or 1) < 0.65:
            yield "transparent vector", normalized(page, draw["rect"]), 0.6
    h, w = base.shape[:2]
    # Detect colour concentration without assuming particular brand colours.
    for a, b in [(0, h // 5), (h * 4 // 5, h)]:
        band = base[a:b]
        mask = np.ptp(band, axis=2) > 65
        if mask.sum() > w * h * 0.0002:
            x, y, u, v = bounds(mask)
            yield (
                "colour logo candidate",
                [x, (y * (b - a) + a) / h, u, (v * (b - a) + a) / h],
                0.55,
            )
    if profile["ocr"]:
        pm = fitz.Pixmap(fitz.csRGB, w, h, base.tobytes(), False)
        result = subprocess.run(
            ["tesseract", "stdin", "stdout", "-l", "eng", "--psm", "11", "tsv"],
            input=pm.tobytes(),
            capture_output=True,
            timeout=45,
            check=True,
        )
        for row in result.stdout.decode().splitlines():
            f = row.split("\t", 11)
            if len(f) == 12 and f[0] == "5" and match(f[-1], profile["terms"]):
                x, y, u, v = map(int, f[6:10])
                yield (
                    "OCR banner",
                    [x / w, y / h, (x + u) / w, (y + v) / h],
                    max(0, float(f[10]) / 100),
                )


def detect(doc, page, stream, profile, checksum):
    base = pixels(page)
    items = list(candidates(doc, page, stream, profile, base))
    for annot in page.annots():
        if annot.type[1] == "Watermark":
            items.append(
                {
                    "kind": "watermark annotation",
                    "method": "native",
                    "xref": annot.xref,
                    "rect": normalized(page, annot.rect),
                    "confidence": 0.99,
                    "reason": "Protected annotation"
                    if annot.info.get("content")
                    else "",
                }
            )
    for kind, rect, confidence in hints(page, base, profile):
        x, y, u, v = rect
        if x >= u or y >= v:
            continue
        if any(
            fitz.Rect(r["rect"]).intersects(fitz.Rect(rect))
            and r["method"] != "review"
            and r.get("removed")
            and not r["reason"]
            for r in items
        ):
            continue
        items.append(
            {
                "kind": kind,
                "method": "review",
                "rect": rect,
                "confidence": confidence,
                "reason": "No isolated promotional object proven",
            }
        )
        if len(items) >= 64:
            break
    for oc in doc.get_ocgs().values():
        if re.search("watermark|promo", oc["name"], re.IGNORECASE) or match(
            oc["name"], profile["terms"]
        ):
            items.append(
                {
                    "kind": "optional content group",
                    "rect": [0, 0, 1, 1],
                    "method": "review",
                    "confidence": 0.7,
                    "reason": "Document-wide layer requires manual inspection",
                }
            )
            break
    for entry in profile["regions"]:
        if entry["sha256"] != checksum or entry["page"] != page.number + 1:
            continue
        reason = ""
        try:
            isolated(page, entry["rect"])
        except ValueError as e:
            reason = str(e)
        items.append(
            {
                "kind": "operator-selected scan margin",
                "rect": entry["rect"],
                "method": "raster",
                "confidence": 0.9,
                "reason": reason,
            }
        )
    for r in items:
        r["page"] = page.number + 1
        if (
            r["method"] not in profile["methods"]
            or r["confidence"] < profile["threshold"]
        ):
            r["reason"] = r["reason"] or "Profile restriction"
        r["id"] = key([checksum, profile, r])[:24]
    return items
