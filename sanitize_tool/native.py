"""Only remove balanced, self-contained page operations. Never rewrite shared resources."""

from collections import Counter

import fitz
from pypdf.generic import ContentStream

from .validate import bounds, delta, pixels, traces


def detach(page, refs):
    # Detach page-local references only. Resources may be shared.
    remaining = [x for x in page.get_contents() if x not in refs]
    page.parent.xref_set_key(
        page.xref, "Contents", "[" + " ".join(f"{x} 0 R" for x in remaining) + "]"
    )


def independent(page, stream):
    # Only exact full-stream matches qualify. Fall back to operation replay
    # when multiple streams interact or references repeat.
    refs = page.get_contents()
    if len(refs) < 2 or len(refs) > 128 or len(set(refs)) != len(refs):
        return {}
    ranges = {}
    start = 0
    for x in refs:
        part = ContentStream(None, stream.pdf)
        part.set_data(page.parent.xref_stream(x))
        end = start + len(part.operations)
        if part.operations != stream.operations[start:end]:
            return {}
        ranges[(start, end)] = x
        start = end
    return ranges if start == len(stream.operations) else {}


def groups(ops):
    depth = 0
    start = None
    for i, (_, op) in enumerate(ops):
        if op == b"q":
            if not depth:
                start = i
            depth += 1
        elif op == b"Q":
            depth -= 1
            if depth < 0:
                raise ValueError("Unbalanced graphics state")
            if depth == 0:
                yield start, i + 1
    if depth:
        raise ValueError("Unbalanced graphics state")


def apply(page, stream, ranges):
    if not ranges:
        return
    skip = {i for a, b in ranges for i in range(a, b)}
    rebuilt = ContentStream(None, stream.pdf)
    rebuilt.operations = [op for i, op in enumerate(stream.operations) if i not in skip]
    doc = page.parent
    x = doc.get_new_xref()
    doc.update_object(x, "<<>>")
    doc.update_stream(x, rebuilt.get_data())
    page.set_contents(x)


def match(text, terms):
    compact = "".join(text.casefold().split())
    return any("".join(t.casefold().split()) in compact for t in terms)


def promo(text, terms):
    compact = "".join(text.casefold().split())
    choices = sorted(
        {"".join(t.casefold().split()) for t in terms}, key=len, reverse=True
    )
    if not compact or len(compact) > 2048:
        return False
    while compact:
        prefix = next((t for t in choices if compact.startswith(t)), None)
        if not prefix:
            return False
        compact = compact[len(prefix) :]
    return True


def candidates(doc, page, stream, profile, base):
    terms = profile["terms"]
    before = traces(page)
    ops = stream.operations
    if len(before) > 100000 or len(ops) > 100000:
        raise ValueError("Operation limit")
    whole = independent(page, stream)
    page_has_term = match("".join(chr(c[0]) for c in before), terms)
    marked = []
    active = set()
    for idx, (args, op) in enumerate(ops):
        if op in (b"BDC", b"BMC"):
            marked.append("Watermark" in str(args))
        elif op == b"EMC" and marked:
            marked.pop()
        if any(marked):
            active.add(idx)
        if len(marked) > 64:
            raise ValueError("Marked content nesting limit")
    budget = 16
    for a, b in groups(ops):
        chunk = ops[a:b]
        tokens = [op for _, op in chunk]
        text = any(t in tokens for t in (b"Tj", b"TJ", b"'", b'"'))
        image = tokens.count(b"Do") == 1
        vector = b"gs" in tokens and any(k in tokens for k in (b"S", b"f", b"f*", b"B"))
        if not (text or image or vector) or b"BI" in tokens:
            continue
        if (
            text
            and not image
            and not any(
                match(str(args), terms) for args, t in chunk if t in (b"TJ", b"Tj")
            )
            and not page_has_term
        ):
            continue
        if budget <= 0:
            yield {
                "kind": "inspection limit",
                "method": "review",
                "rect": [0, 0, 1, 1],
                "confidence": 0,
                "reason": "Too many drawing groups",
            }
            break
        budget -= 1
        with fitz.open(stream=doc.tobytes(), filetype="pdf") as trial:
            target = trial[page.number]
            ref = whole.get((a, b))
            if ref:
                detach(target, {ref})
            else:
                apply(target, stream, [(a, b)])
            target = trial.reload_page(target)
            after = traces(target)
            removed = Counter(before) - Counter(after)
            lost = [c for c in before if c in removed]
            value = "".join(chr(c[0]) for c in lost)
            if lost and not match(value, terms):
                continue
            rect = bounds(delta(base, pixels(target)))
            if not rect:
                continue
            x, y, u, v = rect
            area = (u - x) * (v - y)
            tagged = a in active
            if not lost and area > 0.16 and not tagged:
                continue
            if not lost and not (vector or image):
                continue
            kind = (
                "promotional text"
                if lost
                else "watermark layer"
                if tagged
                else "transparent vector"
                if vector
                else "possible logo"
            )
            # Do not treat a mixed text/graphic group as a text-only overlay.
            pure = not any(
                t in tokens for t in [b"Do", b"S", b"f", b"B", b"f*", b"INLINE IMAGE"]
            )
            isolated = image and all(
                t in (b"q", b"Q", b"cm", b"Do", b"gs") for t in tokens
            )
            reason = ""
            # A small edit can be one piece of a fragmented scan, not a logo.
            # Never offer to detach unmarked interior image or mask fragments.
            if image and not tagged and not (v <= 0.2 or y >= 0.8):
                reason = "Untagged interior artwork or scan fragment"
            if image:
                name = next(str(args[0]).lstrip("/") for args, t in chunk if t == b"Do")
                if any(
                    item[7] == name
                    and doc.xref_get_key(item[0], "ImageMask")[1] == "true"
                    for item in page.get_images()
                ):
                    reason = "Image mask may contain academic ink"
            if not lost:
                paints = Counter(page.get_bboxlog()) - Counter(target.get_bboxlog())
                if sum(paints.values()) != 1 or any(
                    fitz.Rect(box).get_area() > 0.25 * page.rect.get_area()
                    for kind, box in paints
                ):
                    reason = "Large scan or composite artwork"
                if not target.get_bboxlog():
                    reason = "Only page artwork"

            if lost and (not promo(value, terms) or not pure):
                reason = "Mixed text, attribution or protected reference"
            elif not lost and not (isolated or vector):
                reason = "Complex graphical group"
            elif len(lost) != sum(removed.values()) or Counter(after) - Counter(before):
                reason = "Ambiguous glyphs"
            elif area > 0.65:
                reason = "Extensive overlap"
            yield {
                "kind": kind,
                "method": "native" if ref else "reconstruct",
                "stream_ref": ref,
                "rect": rect,
                "range": [a, b],
                "removed": lost,
                "confidence": 0.98
                if tagged or lost
                else 0.86
                if isolated or vector
                else 0.5,
                "reason": reason,
            }
