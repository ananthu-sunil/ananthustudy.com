import base64
import json
from html import escape

import fitz
import numpy as np

from .validate import delta, pixels, window


def image(im):
    h, w = im.shape[:2]
    if not h or not w:
        return ""
    pm = fitz.Pixmap(fitz.csRGB, w, h, im.tobytes(), False)
    return (
        '<img loading="lazy" alt="Private comparison" src="data:image/png;base64,'
        + base64.b64encode(pm.tobytes()).decode()
        + '">'
    )


def trio(a, b):
    diff = np.zeros_like(a) + 255
    diff[delta(a, b)] = [186, 18, 45]
    return "<div>" + image(a) + image(b) + image(diff) + "</div>"


def html(f, source, output, manifest):
    f.write("""<!doctype html><meta charset=utf-8><meta http-equiv="Content-Security-Policy" content="default-src 'none'; img-src data:; style-src 'unsafe-inline'"><title>Private preservation review</title>
<style>body{max-width:1250px;margin:auto;padding:24px;color:#182d46;font:16px/1.5 system-ui}div{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:10px}img{width:100%;border:1px solid #ccd}pre{white-space:pre-wrap;overflow-wrap:anywhere}h2{border-top:2px solid;padding-top:1em}p{overflow-wrap:anywhere}</style>
<h1>Private preservation review</h1><p>Original · Derived · Differences in red. Inspect every page, including equations, Malayalam, diagrams and source notices. Machine checks cannot establish academic accuracy or redistribution rights.</p>""")
    f.write(
        "<pre>"
        + escape(
            json.dumps(
                {k: v for k, v in manifest.items() if k != "regions"},
                indent=2,
                ensure_ascii=False,
            )
        )
        + "</pre>"
    )
    for p in source:
        f.write(f"<h2>Page {p.number + 1}</h2>")
        a = pixels(p, 1100)
        b = pixels(output[p.number], 1100)
        f.write(trio(a, b))
        for r in manifest["regions"]:
            if r["page"] != p.number + 1:
                continue
            f.write(
                "<p>"
                + escape(
                    f"{r['id']} · {r['kind']} · {r['method']} · {r['confidence']:.2f} · {r['status']} · {r['reason']}"
                )
                + "</p>"
            )
            f.write(trio(window(a, r["rect"]), window(b, r["rect"])))
        if f.tell() > 160000000:
            raise ValueError("Review evidence exceeds 160 MB limit")
