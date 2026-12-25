import json
import re
import subprocess
import unicodedata
from datetime import date
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]
T = json.loads(
    subprocess.check_output(
        [
            "node",
            "--input-type=module",
            "-e",
            "import * as t from './src/catalogue/taxonomy.ts'; console.log(JSON.stringify(t))",
        ],
        cwd=ROOT,
    )
)
ACADEMIC = [
    "board",
    "class",
    "streams",
    "subject",
    "exam",
    "year",
    "session",
    "medium",
    "type",
]
EDIT = ACADEMIC + [
    "title",
    "publisher",
    "source_url",
    "attribution",
    "rights",
    "evidence",
    "verification",
    "paper_id",
    "notes",
    "decision",
]
FIELDS = [
    "id",
    "filename",
    "normalized",
    "checksum",
    "size",
    "pages",
    "quality",
    "reason",
    "pdf_title",
    "duplicate",
    "status",
    "added",
    "updated",
    "answer_key",
] + EDIT


def slug(text):
    return re.sub("[^a-z0-9]+", "-", unicodedata.normalize("NFKC", text).lower()).strip(
        "-"
    )


def parse(name):
    # Explicit positional schema only. Never infer a board, stream or medium.
    values = Path(name).stem.split("__")
    if len(values) != len(ACADEMIC):
        return {}
    row = dict(zip(ACADEMIC, values))
    row["streams"] = "" if row["streams"] == "none" else row["streams"]
    return normalize(row)


def normalize(row):
    values = {k: str(row.get(k, "")).strip() for k in EDIT}
    for k in ACADEMIC:
        if k not in ("streams", "year"):
            values[k] = slug(values[k])
    values["streams"] = ",".join(
        sorted({slug(s) for s in values["streams"].split(",") if s.strip()})
    )
    return values


def validate(r, complete=True):
    if any(len(r[k]) > 1000 or re.search(r"[\x00-\x1f]", r[k]) for k in EDIT):
        raise ValueError("invalid text")
    if complete and any(
        not r[k]
        for k in ACADEMIC + ["publisher", "attribution", "title"]
        if k != "streams"
    ):
        raise ValueError("missing metadata")
    for key, domain in [
        ("board", "boards"),
        ("class", "grades"),
        ("subject", "subjects"),
        ("exam", "exams"),
        ("medium", "media"),
        ("type", "types"),
    ]:
        if r[key] and r[key] not in T[domain]:
            raise ValueError(key)
    if r["year"] and not (
        re.fullmatch("[0-9]{4}", r["year"])
        and 1900 <= int(r["year"]) <= date.today().year
    ):
        raise ValueError("year")
    if r["board"]:
        b = T["boards"][r["board"]]
        if (r["class"] and r["class"] not in b["classes"]) or (
            r["year"] and int(r["year"]) < b["firstYear"]
        ):
            raise ValueError("board range")
    streams = r["streams"].split(",") if r["streams"] else []
    if any(s not in T["streams"] for s in streams):
        raise ValueError("stream")
    if r["class"]:
        g = T["grades"][r["class"]]
        if r["exam"] and r["exam"] not in g["exams"]:
            raise ValueError("exam mismatch")
        if any(s not in g["groups"] for s in streams):
            raise ValueError("stream mismatch")
        if (
            r["subject"]
            and r["subject"] not in g["common"]
            and (
                not streams or any(r["subject"] not in g["groups"][s] for s in streams)
            )
        ):
            raise ValueError("subject mismatch")
    if r["paper_id"] and not re.fullmatch("r-[a-f0-9]{24}", r["paper_id"]):
        raise ValueError("paper_id")
    if r["source_url"]:
        u = urlsplit(r["source_url"])
        if (
            u.scheme != "https"
            or not u.hostname
            or u.username is not None
            or u.query
            or u.fragment
            or u.port
            or not re.fullmatch(r"[A-Za-z0-9.-]+", u.netloc)
            or "." not in u.netloc
            or "\\" in r["source_url"]
        ):
            raise ValueError("use a clean public HTTPS source")
    for k, choices in [
        ("rights", ["", "pending", "verified", "link-only", "denied"]),
        ("verification", ["", "pending", "verified"]),
        ("decision", ["", "review", "reject"]),
    ]:
        if r[k] not in choices:
            raise ValueError(k)
    for k in ("title", "publisher", "attribution"):
        if re.search(r"[/\\]|://|^[=+@]", r[k]):
            raise ValueError("unsafe public text")


def normalized(r):
    return "-".join([slug(r[k]) for k in ACADEMIC if r[k]] + [r["id"]]) + ".pdf"
