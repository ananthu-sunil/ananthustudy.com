"""Public projections and managed local releases."""

import hashlib
import json
import os
import re
import shutil
import tempfile
from pathlib import Path
from typing import Protocol

from .inventory import encode
from .metadata import ACADEMIC, EDIT, slug, validate


def seal(r):
    return hashlib.sha256(
        encode([r[k] for k in EDIT + ["id", "checksum", "quality", "size", "pages"]])
    ).hexdigest()


def eligible(r):
    validate(r)
    if (
        not re.fullmatch(r"r-[a-f0-9]{24}", r["id"])
        or not re.fullmatch(r"[a-f0-9]{64}", r["checksum"])
        or r["quality"] not in ("searchable", "image-only", "mixed", "graphics")
        or r["size"] < 100
        or r["pages"] < 1
    ):
        raise ValueError("invalid inspection or identity")
    if (
        r["decision"] in ("review", "reject")
        or r["verification"] != "verified"
        or not r["evidence"]
    ):
        raise ValueError("requires verified review and evidence")
    if r["rights"] == "link-only":
        if not r["source_url"]:
            raise ValueError("missing link")
    elif r["rights"] != "verified":
        raise ValueError("no redistribution permission")
    if r["duplicate"] and not r["notes"]:
        raise ValueError("document duplicate decision in notes")


def manifest(rows):
    result = {}
    hashes = set()
    for r in sorted(rows, key=lambda r: r["id"]):
        if r["status"] not in ("approved", "published"):
            continue
        eligible(r)
        if r.get("seal") != seal(r):
            raise ValueError("approval changed")
        key = r["id"]
        if key in result or r["checksum"] in hashes:
            raise ValueError("duplicate publication")
        hashes.add(r["checksum"])
        fields = {
            k: r[k]
            for k in ["id", "title", "publisher", "attribution", "added", "updated"]
            + ACADEMIC
        }
        fields.update(
            slug=slug(r["title"]) + "-" + key,
            streams=r["streams"].split(",") if r["streams"] else [],
            year=int(r["year"]),
            source=r["publisher"],
            sourceUrl=r["source_url"],
            licence=r["rights"],
            status="external" if r["rights"] == "link-only" else "available",
        )
        if fields["status"] == "available":
            fields.update(
                documentRef="/papers/approved/" + r["checksum"] + ".pdf",
                sha256=r["checksum"],
                fileSize=r["size"],
                pageCount=r["pages"],
            )
        if r["paper_id"]:
            fields["paperId"] = r["paper_id"]
        result[key] = fields
    for item in result.values():
        if "paperId" not in item:
            continue
        parent = result.get(item["paperId"])
        field = {"answer-key": "answerKeyId", "solution": "solutionId"}.get(
            item["type"]
        )
        if (
            not field
            or not parent
            or parent["type"] not in ("paper", "model")
            or field in parent
            or any(parent[k] != item[k] for k in ACADEMIC if k != "type")
        ):
            raise ValueError("missing, duplicate or incompatible relationship")
        parent[field] = item["id"]
    return list(result.values())


class Storage(Protocol):
    def put(self, source: Path, digest: str) -> None: ...


class Local:
    def __init__(self, folder):
        self.folder = folder

    def put(self, source, digest):
        if len(digest) != 64 or any(c not in "0123456789abcdef" for c in digest):
            raise ValueError("unsafe key")
        data = source.read_bytes()
        if b"AnanthuSyntheticFixture" in data and os.getenv("STUDY_QA_BUILD") != "1":
            raise ValueError("test fixture")
        if hashlib.sha256(data).hexdigest() != digest:
            raise ValueError("changed file")
        (self.folder / (digest + ".pdf")).write_bytes(data)


def safe(root, name):
    file = root / name
    if (
        file.is_symlink()
        or not file.resolve().is_relative_to(root)
        or not file.is_file()
    ):
        raise ValueError("unsafe or missing file")
    return file


def publish(output, rows, root, dry=False):
    items = manifest(rows)
    by_id = {r["id"]: r for r in rows}
    target = output / "public/papers/approved"
    if any(p.is_symlink() for p in (target, target.parent, target.parent.parent)):
        raise ValueError("unsafe output")
    if target.exists() and (
        not (target / "manifest.json").is_file()
        or any(
            f.is_symlink()
            or f.name != "manifest.json"
            and (f.suffix != ".pdf" or len(f.stem) != 64)
            for f in target.iterdir()
        )
    ):
        raise ValueError("unmanaged output")
    if target.exists():
        previous = json.loads((target / "manifest.json").read_text("utf8"))
        if any(item["id"] not in by_id for item in previous):
            raise ValueError("output belongs to another inventory")
        expected = {"manifest.json"} | {
            item["sha256"] + ".pdf" for item in previous if "sha256" in item
        }
        if any(not f.is_file() or f.name not in expected for f in target.iterdir()):
            raise ValueError("unmanaged release files")
    if dry:
        return items
    output.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=output) as temp:
        stage = Path(temp) / "next"
        stage.mkdir()
        adapter: Storage = Local(stage)
        for item in items:
            if "sha256" in item:
                adapter.put(safe(root, by_id[item["id"]]["filename"]), item["sha256"])
        (stage / "manifest.json").write_bytes(encode(items))
        target.parent.mkdir(parents=True, exist_ok=True)
        # Keep rollback outside public. Refuse to overwrite a prior interrupted swap.
        old = output / ".content-rollback"
        if old.exists():
            raise ValueError("recover previous release first")
        if target.exists():
            os.replace(target, old)
        try:
            os.replace(stage, target)
        except OSError:
            if old.exists():
                os.replace(old, target)
            raise
        if old.exists():
            shutil.rmtree(old)
    return items
