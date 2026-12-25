import base64
import hashlib
import json
import os
import re
from functools import lru_cache
from html import escape
from pathlib import Path
from xml.etree.ElementTree import tostring

import fitz
from defusedxml.ElementTree import fromstring
from fontTools.ttLib import TTFont
from playwright.sync_api import sync_playwright

HERE = Path(__file__).parent
MASTER = json.loads((HERE / "master.json").read_text("utf8"))
CSS = (HERE / "master.css").read_text("utf8")


def data(data, kind):
    return "data:" + kind + ";base64," + base64.b64encode(data).decode()


@lru_cache(maxsize=2)
def fonts(directory):
    roots = (
        [Path(directory)]
        if directory
        else [
            Path("/usr/share/fonts/truetype") / d
            for d in ["liberation", "liberation2", "noto", "dejavu"]
        ]
    )
    css = ""
    codes = set()
    hashes = {}
    for family, name, style, weight in MASTER["fonts"]:
        path = next((d / name for d in roots if (d / name).is_file()), None)
        if not path:
            raise ValueError("Missing " + name + " in DIGITIZE_FONTS")
        with TTFont(path) as f:
            if f["name"].getDebugName(6).removesuffix("-Regular") != name[
                :-4
            ].removesuffix("-Regular"):
                raise ValueError("Wrong font " + str(f["name"].getDebugName(6)))
            codes.update(f.getBestCmap())
        raw = path.read_bytes()
        hashes[name] = hashlib.sha256(raw).hexdigest()
        css += f"@font-face{{font-family:{family};font-style:{style};font-weight:{weight};src:url({data(raw, 'font/ttf')})}}"
    return css, codes, hashes


def mathml(expr):
    root = fromstring(expr)
    if root.tag != "math" or any(
        el.tag
        not in [
            "math",
            "mi",
            "mn",
            "mo",
            "mtext",
            "mrow",
            "mfrac",
            "msup",
            "msub",
            "msubsup",
            "msqrt",
            "mroot",
            "mover",
            "munder",
            "munderover",
            "mtable",
            "mtr",
            "mtd",
        ]
        or el.attrib
        for el in root.iter()
    ):
        raise ValueError("Use plain MathML without attributes")
    return tostring(root, encoding="unicode")


def asset(work, key):
    if not re.fullmatch(r"assets/[A-Za-z0-9_-]+\.png", key):
        raise ValueError("Invalid asset")
    path = work / key
    if (
        not path.resolve().is_relative_to(work.resolve())
        or path.is_symlink()
        or path.stat().st_size > 15000000
    ):
        raise ValueError("Unsafe asset")
    with path.open("rb") as f:
        header = f.read(24)
    if (
        header[:8] != bytes.fromhex("89504e470d0a1a0a")
        or not 0
        < int.from_bytes(header[16:20]) * int.from_bytes(header[20:24])
        <= 16000000
    ):
        raise ValueError("Invalid PNG dimensions")
    return path


def block(q, w):
    text = escape(str(q.get("text", "")))
    if q.get("score") is not None and not q.get("printed_number"):
        text = '<span class="score">(' + escape(str(q["score"])) + ")</span>" + text
    html = '<div class="text">' + text + "</div>"
    if q.get("math"):
        html += mathml(q["math"])
    if q.get("asset"):
        src = data(asset(w, q["asset"]).read_bytes(), "image/png")
        html += f'<img src="{src}" style="width:{min(430, max(25, float(q.get("width", 260))))}pt">'
    if q.get("table"):
        html += (
            "<table>"
            + "".join(
                "<tr>" + "".join("<td>" + escape(c) + "</td>" for c in row) + "</tr>"
                for row in q["table"]
            )
            + "</table>"
        )
    if q.get("options"):
        html += (
            '<div class="options">'
            + "".join("<div>" + block(x, w) + "</div>" for x in q["options"])
            + "</div>"
        )
    return html + "".join(
        '<div class="part">' + block(x, w) + "</div>" for x in q.get("parts", [])
    )


def heading(m):
    year = {
        "plus-one": "FIRST YEAR HIGHER SECONDARY",
        "plus-two": "SECOND YEAR HIGHER SECONDARY",
        "sslc": "SSLC",
    }.get(m.get("class"), "")
    return " ".join(
        filter(
            None,
            [
                year,
                m.get("exam_title", ""),
                "EXAMINATION,",
                m.get("month", ""),
                "–",
                str(m.get("year", "")),
            ],
        )
    ).upper()


def cover(doc):
    m = doc["meta"]

    def field(k):
        return escape(str(m.get(k) or "________"))

    lines = (
        '<div class="reg">Reg. No. : ......................................<br>Name : ..........................................</div><h1>'
        + escape(heading(m))
        + "</h1>"
    )
    part = "Part – " + field("part") if m.get("part") else "&nbsp;"
    lines += f'<div class="row">{part}<span>Time : {field("duration")}</span></div><div class="row"><b>{field("subject").replace("-", " ").upper()}</b><span>Cool-off time : {field("cool")}</span></div><div class="row">Maximum : {field("maximum")} Scores</div>'
    lines += "<section>"
    for lang in doc["languages"]:
        if lang not in ("en", "ml"):
            raise ValueError("Invalid language")
        values = doc["instructions"].get(lang, [])
        if values:
            lines += (
                '<div class="'
                + lang
                + '"><b><i>'
                + escape(values[0])
                + "</i></b><ul>"
                + "".join("<li>" + escape(t) + "</li>" for t in values[1:])
                + "</ul></div>"
            )
    return lines + "</section>"


def render(doc, w, out):
    css, codes, hashes = fonts(os.getenv("DIGITIZE_FONTS", ""))
    rights = doc["rights"]
    if rights.get("omit_marks") and not rights.get("permission"):
        raise ValueError("Missing omission authority")
    attribution = rights.get("attribution", "")
    if not rights.get("omit_marks"):
        attribution += "  " + (
            rights.get("marks") or "Private draft · Source markings require review"
        )
    if doc.get("branding"):
        attribution += "  ·  AnanthuStudy"
    notice = ""
    if rights.get("mark_asset") and not rights.get("omit_marks"):
        notice = (
            '<img class="notice" src="'
            + data(asset(w, rights["mark_asset"]).read_bytes(), "image/png")
            + '">'
        )
    if not doc["blocks"]:
        raise ValueError("No body detected. Review source regions first")
    fragments = []
    if len(attribution) > 130:
        fragments.append([True, '<div class="text">' + escape(attribution) + "</div>"])
        attribution = "Private draft · Source notices follow the instructions"
    for lang in doc["languages"]:
        if lang not in ("en", "ml"):
            raise ValueError("Invalid language")
        items = [x for x in doc["blocks"] if x["lang"] == lang]
        for i, q in enumerate(items):
            cls = "heading" if q["kind"] == "section" else "q"
            number = "" if q.get("printed_number") else escape(str(q.get("number", "")))
            html = block(q, w)
            if cls == "q":
                html = (
                    "<div>"
                    + (number + "." if number else "")
                    + "</div><div>"
                    + html
                    + "</div>"
                )
            if len(html) > 20000000:
                raise ValueError("Block too large")
            fragments.append(
                [i == 0, f'<div class="{lang}"><div class="{cls}">{html}</div></div>']
            )
    if len(fragments) > 8000 or sum(len(item[1]) for item in fragments) > 80000000:
        raise ValueError("Split oversized draft")
    with sync_playwright() as pw:
        b = pw.chromium.launch(executable_path=os.getenv("DIGITIZE_CHROMIUM") or None)
        page = b.new_page(offline=True)
        page.set_content(
            "<!doctype html><meta charset=utf-8><style>"
            + css
            + CSS
            + "</style><article>"
            + notice
            + "<header>"
            + escape(attribution)
            + "</header><main>"
            + cover(doc)
            + "</main><footer><span></span><span></span><span></span></footer></article>"
        )
        result = page.evaluate(
            """async items=>{
   await Promise.all(Array.from(document.fonts,f=>f.load()))
   const first=document.querySelector('article')
   const title=first.querySelector("h1"); title.style.marginTop=Math.max(0,38.5-(title.offsetHeight*0.75-26))+"pt"
   const label=first.querySelector(".row b"),time=label.nextElementSibling
   if(label.getBoundingClientRect().right+5>time.getBoundingClientRect().left){
     time.style.position="static";time.style.display="block";time.style.textAlign="right"
     title.style.marginTop=Math.max(0,parseFloat(title.style.marginTop)-19)+"pt"
   }
   function next(){
    const p=first.cloneNode(true);p.querySelector('main').replaceChildren();document.body.append(p);return p.querySelector('main')
   }
   const front=first.querySelector('main')
   if(front.scrollHeight>front.clientHeight+1){
      const instructions=front.querySelector('section')
      const tail=instructions.lastElementChild
      if(tail){
       const more=next(),panel=document.createElement('section')
       more.append(panel);panel.append(tail)
      }
   }
   let box
   for(const [start,html] of items){
    if(start)box=next()
    box.insertAdjacentHTML('beforeend',html)
    const el=box.lastElementChild
    await Promise.all(Array.from(el.querySelectorAll('img'),i=>i.decode()))
    if(box.scrollHeight>box.clientHeight+1){
     let prev=el.previousElementSibling
     box=next()
     if(prev?.querySelector('.heading'))box.append(prev)
     box.append(el)
    }
   }
   const pages=Array.from(document.querySelectorAll('article')),errors=[]
   pages.forEach((p,i)=>{
    const foot=p.querySelector('footer'),box=p.querySelector('main')
    foot.children[1].textContent=i+1
    if(i%2==0&&i+1<pages.length)foot.lastChild.textContent='P.T.O.'
    if(box.scrollHeight>box.clientHeight+1||box.scrollWidth>box.clientWidth+1||p.querySelector('header').getBoundingClientRect().bottom>box.getBoundingClientRect().top)errors.push(i+1)
   })
   return [document.body.innerText,errors,pages.length]
  }""",
            fragments,
        )
        missing = sorted(
            {
                c
                for c in result[0]
                if ord(c) not in codes and not c.isspace() and c not in "\u200c\u200d"
            }
        )
        if missing:
            raise ValueError("Unsupported glyphs " + repr(missing))
        if result[1]:
            raise ValueError(
                "Overflow on pages "
                + str(result[1])
                + "; split long blocks into continuations"
            )
        pdf = page.pdf(prefer_css_page_size=True, print_background=True)
        b.close()
    with fitz.open(stream=pdf, filetype="pdf") as d:
        if len(d) != result[2]:
            raise ValueError("Unexpected pagination")
        embedded = set()
        for i, p in enumerate(d):
            if abs(p.rect.width - 595) > 2 or abs(p.rect.height - 842) > 2:
                raise ValueError("Page size")
            for ref, ext, _, name, *_ in p.get_fonts():
                face = name.split("+")[-1]
                if ext == "n/a" or not face.startswith(
                    (
                        "LiberationSerif",
                        "NotoSerifMalayalam",
                        "DejaVuMathTeXGyre",
                        "DejaVuSans",
                    )
                ):
                    raise ValueError("Unexpected font " + name)
                embedded.add(face)
            p.get_pixmap().save(w / f"preview-{i + 1:02}.png")
        d.set_metadata({})
        pdf = d.tobytes(garbage=4, deflate=True, no_new_id=True)
    out.write_bytes(pdf)
    return {
        "template": MASTER["version"],
        "sha256": hashlib.sha256(pdf).hexdigest(),
        "fonts": hashes,
        "embedded": sorted(embedded),
        "pages": result[2],
        "overflow": result[1],
    }
