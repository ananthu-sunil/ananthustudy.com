"""A small, isolated, explicitly reviewed scan margin on a solid white field."""

import fitz
import numpy as np

from .validate import window


def isolated(page, rect, replace=False):
    x, y, u, v = rect
    images = page.get_image_info(xrefs=True)
    if (
        len(images) != 1
        or page.get_drawings()
        or page.get_texttrace()
        or list(page.annots())
        or page.rotation
    ):
        raise ValueError("Need a single unrotated scan without other layers")
    i = images[0]
    ref = i["xref"]
    if not ref or (u - x) * (v - y) > 0.045 or not (v <= 0.15 or y >= 0.85):
        raise ValueError("Only small top or bottom scan margins")
    doc = page.parent
    if any(
        other.number != page.number
        and any(item[0] == ref for item in other.get_images())
        for other in doc
    ):
        raise ValueError("Shared scan")
    if any(
        doc.xref_get_key(ref, k)[0] != "null"
        for k in ("Decode", "Mask", "SMask", "ImageMask", "OC")
    ):
        raise ValueError("Masked or transformed scan")
    if tuple(i["transform"]) != (page.rect.width, 0, 0, page.rect.height, 0, 0):
        raise ValueError("Nontrivial scan transform")
    if (
        doc.xref_get_key(ref, "ColorSpace")[1] not in ("/DeviceRGB", "/DeviceGray")
        or i["bpc"] != 8
    ):
        raise ValueError("Unsupported scan colour space")
    pm = fitz.Pixmap(doc, ref)
    data = (
        np.frombuffer(pm.samples, dtype=np.uint8)
        .reshape(pm.height, pm.width, pm.n)
        .copy()
    )
    roi = window(data, rect)
    if (
        min(roi.shape[:2]) < 10
        or np.min(roi) >= 240
        or any(
            np.min(strip) < 255
            for strip in [roi[:4], roi[-4:], roi[:, :4], roi[:, -4:]]
        )
    ):
        raise ValueError("No clean isolated white perimeter")
    if replace:
        roi[:] = 255
        doc.xref_set_key(ref, "DecodeParms", "null")
        doc.update_stream(ref, data.tobytes())
    return data
