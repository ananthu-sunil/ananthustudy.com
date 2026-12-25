"""Local file review. No network access or PDF rewriting."""

import re
from hashlib import sha256

from pypdf import PdfReader
from pypdf.generic import IndirectObject, StreamObject


def inspect(path, mb=24, pages=120, objects=30000):
    size = path.stat().st_size
    result = {
        "size": size,
        "pages": 0,
        "checksum": "",
        "quality": "invalid",
        "reason": "",
        "pdf_title": "",
    }
    try:
        with path.open("rb") as f:
            h = sha256()
            for part in iter(lambda: f.read(1048576), b""):
                h.update(part)
            result["checksum"] = h.hexdigest()
            if not 100 <= size <= mb * 1048576:
                raise ValueError("size limit")
            f.seek(0)
            if f.read(5) != b"%PDF-":
                raise ValueError("invalid signature")
            f.seek(max(0, size - 2048))
            if b"%%EOF" not in f.read():
                raise ValueError("missing EOF")
            f.seek(0)
            pdf = PdfReader(f, strict=True)
            if pdf.is_encrypted:
                raise ValueError("encrypted")
            if sum(map(len, pdf.xref.values())) + len(pdf.xref_objStm) > objects:
                raise ValueError("object limit")
            result["pages"] = len(pdf.pages)
            if not 1 <= len(pdf.pages) <= pages:
                raise ValueError("page limit")
            result["pdf_title"] = re.sub(
                r"[\x00-\x1f]", " ", str((pdf.metadata or {}).get("/Title", ""))
            )[:160]
            for gen, ids in pdf.xref.items():
                for num in ids:
                    if num and gen != 65535:
                        check(pdf.get_object(IndirectObject(num, gen, pdf)))
            for num in pdf.xref_objStm:
                check(pdf.get_object(IndirectObject(num, 0, pdf)))
            modes = set()
            total = 0
            for page in pdf.pages:
                dims = [
                    float(x) * page.user_unit
                    for x in (page.cropbox.width, page.cropbox.height)
                ]
                if not all(20 <= d <= 5000 for d in dims):
                    raise ValueError("unsafe dimensions")
                stream = page.get_contents()
                if stream is None:
                    raise ValueError("blank page")
                data = stream.get_data()
                total += len(data)
                if len(data) > 4000000 or total > 32000000:
                    raise ValueError("decoded content limit")
                if page.extract_text().strip():
                    modes.add("searchable")
                elif re.search(rb"\b(Do|BI)\b", data):
                    modes.add("image-only")
                elif re.search(rb"\b(S|f|B)\b", data):
                    modes.add("graphics")
                else:
                    raise ValueError("empty or unsupported page")
            result["quality"] = next(iter(modes)) if len(modes) == 1 else "mixed"
    except Exception as e:  # noqa: BLE001 - quarantine parser failures per document
        result["reason"] = str(e)[:180] if type(e) is ValueError else type(e).__name__
    return result


def check(obj, depth=0):
    if depth > 40:
        raise ValueError("nested objects")
    if isinstance(obj, dict):
        if (
            set(obj)
            & {
                "/JS",
                "/JavaScript",
                "/OpenAction",
                "/AA",
                "/EmbeddedFiles",
                "/XFA",
                "/RichMediaContent",
                "/EF",
            }
            or obj.get("/S")
            in ("/Launch", "/JavaScript", "/SubmitForm", "/GoToR", "/ImportData")
            or obj.get("/Type") == "/EmbeddedFile"
        ):
            raise ValueError("active or embedded content")
        if (
            isinstance(obj, StreamObject)
            and obj.get("/Subtype") == "/Image"
            and int(obj.get("/Width", 0)) * int(obj.get("/Height", 0)) > 32000000
        ):
            raise ValueError("image limit")
        for v in obj.values():
            check(v, depth + 1)
    elif isinstance(obj, list):
        for v in obj:
            check(v, depth + 1)
