"""Independent visual and searchable-layer checks on unrotated page coordinates."""

from collections import Counter

import fitz
import numpy as np


def pixels(page, side=1800):
    # Explicit derotation keeps native geometry, clips and review boxes aligned.
    scale = min(3, side / max(page.rect.width, page.rect.height))
    pm = page.get_pixmap(
        matrix=page.derotation_matrix * fitz.Matrix(scale, scale), alpha=False
    )
    return np.frombuffer(pm.samples, dtype=np.uint8).reshape(pm.height, pm.width, 3)


def geometry(page):
    return [list(page.mediabox), list(page.cropbox), page.rotation, list(page.rect)]


def traces(page):
    result = []
    for t in page.get_texttrace():
        # Include character identity, glyph, origin, writing direction and font.
        for code, glyph, origin, box in t["chars"]:
            result.append(
                (
                    code,
                    glyph,
                    *[round(x, 3) for x in origin],
                    t["font"],
                    round(t["size"], 3),
                    *t["dir"],
                    t["type"],
                )
            )
    return result


def delta(a, b):
    if a.shape != b.shape:
        raise ValueError("Dimensions changed")
    return np.any(a != b, axis=2)


def bounds(mask):
    ys = np.flatnonzero(mask.any(axis=1))
    xs = np.flatnonzero(mask.any(axis=0))
    if not len(xs):
        return None
    h, w = mask.shape
    return [
        float(max(0, xs[0] - 2) / w),
        float(max(0, ys[0] - 2) / h),
        float(min(w, xs[-1] + 3) / w),
        float(min(h, ys[-1] + 3) / h),
    ]


def window(im, rect):
    h, w = im.shape[:2]
    x, y, u, v = rect
    return im[int(y * h) : int(np.ceil(v * h)), int(x * w) : int(np.ceil(u * w))]


def compare(original, derived, regions):
    if geometry(original) != geometry(derived):
        raise ValueError("Page boxes or orientation changed")
    before = traces(original)
    after = traces(derived)
    allowed = Counter()
    for r in regions:
        allowed.update(tuple(c) for c in r.get("removed", []))
    if Counter(before) != Counter(after) + allowed:
        raise ValueError("Unexpected searchable text change")
    kept = []
    for c in before:
        if allowed[c]:
            allowed[c] -= 1
        else:
            kept.append(c)
    if kept != after:
        raise ValueError("Text order changed")
    raster = [r for r in regions if r.get("method") == "raster"]
    if raster:

        def samples(page):
            pm = fitz.Pixmap(page.parent, page.get_image_info(xrefs=True)[0]["xref"])
            return np.frombuffer(pm.samples, dtype=np.uint8).reshape(
                pm.height, pm.width, pm.n
            )

        full = delta(samples(original), samples(derived))
        for r in raster:
            window(full, r["rect"])[:] = False
        if full.any():
            raise ValueError("Unexpected original-resolution scan change")
    mask = delta(pixels(original, 2600), pixels(derived, 2600))
    changed = int(mask.sum())
    for r in regions:
        window(mask, r["rect"])[:] = False
    if mask.any():
        raise ValueError("Pixels changed outside reviewed regions")
    if regions and not changed:
        raise ValueError("No visible change")
    return {
        "page": original.number + 1,
        "geometry": geometry(original),
        "retained_glyphs": len(after),
        "changed_pixels": changed,
        "unexpected_pixels": 0,
    }
