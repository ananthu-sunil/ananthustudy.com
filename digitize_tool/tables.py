"""Bordered table grid detection.

A table is a grid of ruled lines. Horizontal and vertical line masks are
combined, each closed outline is split into cell boxes, and text lines are
assigned to the cell holding their center. Irregular grids (rows with
differing cell counts or misaligned columns) are rejected so that the caller
keeps them as figures for human review. Detected tables are always
``unresolved`` until a person confirms the cell text against the crop.
"""

import cv2
import numpy as np

MIN_CELL = 0.01  # minimum cell side as a fraction of the page side


def line_mask(im):
    """Binary mask of long horizontal and vertical ruled lines."""
    height, width = im.shape
    ink = cv2.threshold(im, 160, 255, cv2.THRESH_BINARY_INV)[1]
    horizontal = cv2.morphologyEx(
        ink,
        cv2.MORPH_OPEN,
        cv2.getStructuringElement(cv2.MORPH_RECT, (max(15, width // 30), 1)),
    )
    vertical = cv2.morphologyEx(
        ink,
        cv2.MORPH_OPEN,
        cv2.getStructuringElement(cv2.MORPH_RECT, (1, max(15, height // 40))),
    )
    return cv2.dilate(cv2.bitwise_or(horizontal, vertical), np.ones((3, 3), np.uint8))


def cluster(values, tolerance):
    """Group sorted values whose neighbors differ by at most ``tolerance``."""
    groups = []
    for v in sorted(values):
        if groups and v - groups[-1][-1] <= tolerance:
            groups[-1].append(v)
        else:
            groups.append([v])
    return groups


def cells(grid, box):
    """Cell boxes (pixels, page coordinates) inside one grid outline."""
    x, y, a, b = box
    roi = cv2.bitwise_not(grid[y : y + b, x : x + a])
    count, _, stats, _ = cv2.connectedComponentsWithStats(roi, connectivity=4)
    height, width = grid.shape
    found = []
    for i in range(1, count):
        cx, cy, cw, ch, area = stats[i]
        if cx == 0 or cy == 0 or cx + cw >= a or cy + ch >= b:
            continue  # background outside the outline
        if cw < MIN_CELL * width or ch < MIN_CELL * height:
            continue
        if area < 0.6 * cw * ch:
            continue  # not a rectangle
        found.append((x + cx, y + cy, x + cx + cw, y + cy + ch))
    return found


def arrange(found):
    """Rows of cells sorted left to right, or None when the grid is irregular."""
    if not found:
        return None
    tolerance = max(4, int(np.median([c[3] - c[1] for c in found]) // 4))
    rows = []
    for centers in cluster([(c[1] + c[3]) // 2 for c in found], tolerance):
        low, high = centers[0], centers[-1]
        rows.append(
            sorted(
                (c for c in found if low <= (c[1] + c[3]) // 2 <= high),
                key=lambda c: c[0],
            )
        )
    if len(rows) < 2 or len(rows[0]) < 2:
        return None
    if len({len(r) for r in rows}) != 1:
        return None
    # Columns must align across rows.
    width = max(c[2] for c in found) - min(c[0] for c in found)
    for column in range(len(rows[0])):
        lefts = [r[column][0] for r in rows]
        if max(lefts) - min(lefts) > max(6, width // 40):
            return None
    return rows


def collect(page, im, n, kept, save, flags):
    """Record bordered tables of page ``n`` in ``page["tables"]``.

    ``kept`` holds the accepted body lines (with ``page``, ``bbox`` and
    ``question``), ``save(box, name)`` writes a crop and returns its asset
    path, and ``flags`` receives a P0 item for each table.
    """
    found = detect(im, page["lines"])
    carried = next(
        (r["question"] for r in reversed(kept) if r["page"] < n and r.get("question")),
        None,
    )
    for i, t in enumerate(found):
        prior = next(
            (
                r["question"]
                for r in reversed(kept)
                if r["page"] == n and r["bbox"][1] < t["bbox"][1] and r.get("question")
            ),
            carried,
        )
        t["question"] = prior
        t["page"] = n
        t["asset"] = save(t["bbox"], f"table-{n}-{i}")
        flags.append(
            {
                "priority": "P0",
                "reason": f"Confirm table cells against the crop on page {n}",
            }
        )
    if found:
        page["tables"] = found


def detect(im, lines):
    """Find bordered tables on a grayscale page image.

    ``lines`` are OCR or native text lines with normalized ``bbox`` and
    ``text``. Returns dicts with a normalized ``bbox``, ``table`` (rows of
    cell text), ``cells`` (normalized boxes by row) and ``unresolved: True``.
    """
    height, width = im.shape
    grid = line_mask(im)
    out = []
    contours = cv2.findContours(grid, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)[0]
    for contour in contours:
        x, y, a, b = cv2.boundingRect(contour)
        if a < 0.1 * width or b < 0.03 * height or a > 0.98 * width:
            continue
        rows = arrange(cells(grid, (x, y, a, b)))
        if not rows:
            continue
        table = []
        for row in rows:
            texts = []
            for left, top, right, bottom in row:
                inside = [
                    l
                    for l in lines
                    if left <= (l["bbox"][0] + l["bbox"][2]) / 2 * width <= right
                    and top <= (l["bbox"][1] + l["bbox"][3]) / 2 * height <= bottom
                ]
                inside.sort(key=lambda l: (l["bbox"][1], l["bbox"][0]))
                texts.append(" ".join(l["text"] for l in inside))
            table.append(texts)
        out.append(
            {
                "bbox": [x / width, y / height, (x + a) / width, (y + b) / height],
                "table": table,
                "cells": [
                    [
                        [l / width, t / height, r / width, d / height]
                        for l, t, r, d in row
                    ]
                    for row in rows
                ],
                "unresolved": True,
            }
        )
    return sorted(out, key=lambda t: (t["bbox"][1], t["bbox"][0]))
