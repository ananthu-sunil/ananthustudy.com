"""Unbordered figure detection and association with questions.

Text-line boxes are blanked from the binarized page, the remaining ink is
closed with a small kernel and connected components of sufficient size and
ink density become figure candidates. This finds diagrams and graphs without
a rectangular border. Each figure is associated with a question by position
and de-duplicated against figures from the other column.
"""

import cv2
import numpy as np

MIN_SIDE = 0.02  # component must exceed 2 % of the page width and height
MIN_DENSITY = 0.005
MAX_DENSITY = 0.60
MAX_PAGE_FRACTION = 0.85  # larger components are page frames, not figures
SAME = 12  # 64x64 mean absolute difference below this means duplicate


EDGE = 0.005  # a component touching the page edge is a scan or binding mark
MARGIN = 0.06  # top and bottom bands hold running headers and watermarks
RULE = 0.03  # a long component thinner than this share of the page is a rule


def scan_artifact(x, y, a, b, width, height):
    """True for page-edge shadows, header or footer bands and divider rules."""
    if x <= EDGE * width or y <= EDGE * height:
        return True
    if x + a >= (1 - EDGE) * width or y + b >= (1 - EDGE) * height:
        return True
    if y + b <= MARGIN * height or y >= (1 - MARGIN) * height:
        return True
    return min(a / width, b / height) <= RULE and max(a / width, b / height) >= 0.2


def detect(im, text_boxes):
    """Return normalized ``[x0, y0, x1, y1]`` boxes of non-text ink regions.

    ``text_boxes`` are normalized boxes of every recognized text line.
    """
    height, width = im.shape
    ink = cv2.threshold(im, 160, 255, cv2.THRESH_BINARY_INV)[1]
    pad = max(2, width // 400)
    for x0, y0, x1, y1 in text_boxes:
        a, b = max(0, int(x0 * width) - pad), max(0, int(y0 * height) - pad)
        c, d = int(x1 * width) + pad, int(y1 * height) + pad
        ink[b:d, a:c] = 0
    size = max(3, width // 150) | 1
    closed = cv2.morphologyEx(
        ink, cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_RECT, (size, size))
    )
    count, _, stats, _ = cv2.connectedComponentsWithStats(closed, connectivity=8)
    found = []
    for i in range(1, count):
        x, y, a, b, _ = stats[i]
        if a <= MIN_SIDE * width or b <= MIN_SIDE * height:
            continue
        if a > MAX_PAGE_FRACTION * width and b > MAX_PAGE_FRACTION * height:
            continue
        if scan_artifact(x, y, a, b, width, height):
            continue
        density = (ink[y : y + b, x : x + a] > 0).mean()
        if MIN_DENSITY <= density <= MAX_DENSITY:
            found.append([x / width, y / height, (x + a) / width, (y + b) / height])
    return sorted(found, key=lambda r: (r[1], r[0]))


def thumbnail(im, box):
    """64x64 grayscale thumbnail of a normalized box."""
    height, width = im.shape
    a, b = int(box[0] * width), int(box[1] * height)
    c, d = max(a + 1, int(box[2] * width)), max(b + 1, int(box[3] * height))
    return cv2.resize(im[b:d, a:c], (64, 64), interpolation=cv2.INTER_AREA).astype(
        np.int16
    )


def same(a, b):
    """True when two thumbnails differ by less than ``SAME`` on average."""
    return float(np.abs(a - b).mean()) < SAME


def overlaps(box, grids, share=0.5):
    """True when at least ``share`` of the smaller box lies inside a grid box."""
    for g in grids:
        w = min(box[2], g[2]) - max(box[0], g[0])
        h = min(box[3], g[3]) - max(box[1], g[1])
        if w <= 0 or h <= 0:
            continue
        small = min(
            (box[2] - box[0]) * (box[3] - box[1]), (g[2] - g[0]) * (g[3] - g[1])
        )
        if small > 0 and w * h / small >= share:
            return True
    return False


def attach(doc, langs):
    """Copy page figures and tables into the question blocks they belong to.

    Each item becomes a child node in the block's ``figures`` or ``tables``
    list, so the renderer places it with the question (10.4) and the verifier
    reviews it on its own path. Table nodes carry their ``table`` rows and stay
    ``unresolved`` until confirmed. An item whose question has no block gets a
    P0 flag; items without a question were already flagged by their detector.
    """
    for n, page in enumerate(doc["pages"], 1):
        for field, kind in (("figures", "figure"), ("tables", "table")):
            for item in page.get(field, []):
                number = item.get("question")
                if number is None:
                    continue
                targets = [
                    b
                    for b in doc["blocks"]
                    if b.get("kind") == "question"
                    and b.get("number") == number
                    and b.get("lang") in langs
                ]
                if not targets:
                    doc["flags"].append(
                        {
                            "priority": "P0",
                            "reason": f"No question {number} block for {kind} on page {n}",
                        }
                    )
                    continue
                box = item["bbox"]
                node = {
                    "kind": kind,
                    "page": n,
                    "bbox": box,
                    "width": (box[2] - box[0]) * 450,
                }
                if kind == "figure":
                    node["asset"] = item["asset"]
                else:
                    node.update(
                        table=item["table"],
                        crop=item["asset"],
                        unresolved=True,
                        reason="table cells need confirmation",
                    )
                for b in targets:
                    b.setdefault(field, []).append(dict(node))


def place(im, n, page, kept, regions, anchors, langs, marks, doc, w, crop):
    """Detect, associate, de-duplicate and save the figures of page ``n``.

    Association order: the numeral of an excluded-language region above the
    figure, else the nearest preceding question on the page, else the open
    question carried from an earlier page, else ``None`` (a P0 item).
    """
    body = [l["bbox"] for l in page["lines"]]
    if n == 1 and not page.get("body"):
        return
    carried = next(
        (r["question"] for r in reversed(kept) if r["page"] < n and r.get("question")),
        None,
    )
    placed = []
    grids = [t["bbox"] for t in page.get("tables", [])]
    for box in detect(im, body):
        cx, cy = (box[0] + box[2]) / 2, (box[1] + box[3]) / 2
        if overlaps(box, grids) or any(
            g[0] <= cx <= g[2] and g[1] <= cy <= g[3] for g in grids
        ):
            continue  # a bordered table, handled by tables.py
        prior = next(
            (
                r["question"]
                for r in reversed(kept)
                if r["page"] == n and r["bbox"][1] < box[1] and r.get("question")
            ),
            carried,
        )
        split = page["split"]
        col = int(bool(split and (box[0] + box[2]) / 2 >= split))
        excluded = regions.get((n, col)) not in (None, *langs)
        if excluded:
            above = [a for a in anchors if a[:2] == (n, col) and a[2] < box[1]]
            if above:
                prior = above[-1][3]
        thumb = thumbnail(im, box)
        twin = next((p for p in placed if same(p["thumb"], thumb)), None)
        if twin:
            # Keep one copy; prefer the one from a region in an active language.
            if twin["question"] is None or (twin["excluded"] and not excluded):
                twin["question"] = prior if prior is not None else twin["question"]
            continue
        placed.append(
            {"question": prior, "bbox": box, "thumb": thumb, "excluded": excluded}
        )
    found = page.setdefault("figures", [])
    for p in placed:
        box = p["bbox"]
        found.append(
            {
                "question": p["question"],
                "bbox": box,
                "asset": crop(im, box, w, f"figure-{n}-{len(found)}"),
            }
        )
        if any(
            m[0] < box[2] and box[0] < m[2] and m[1] < box[3] and box[1] < m[3]
            for m in marks
        ):
            doc["flags"].append(
                {
                    "priority": "P1",
                    "reason": f"Source marking overlaps figure on page {n}",
                }
            )
        if p["question"] is None:
            doc["flags"].append(
                {
                    "priority": "P0",
                    "reason": f"Unassigned figure on page {n}: no question found",
                }
            )
        else:
            doc["flags"].append(
                {
                    "priority": "P1",
                    "reason": f"Check figure on page {n} placed with question {p['question']}",
                }
            )
