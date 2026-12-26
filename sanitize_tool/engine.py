import tempfile
import time
from datetime import UTC, datetime
from pathlib import Path

import fitz
from pypdf import PdfReader

from . import VERSION
from .detect import detect
from .inspect import preflight
from .native import apply, detach
from .pathsafe import check, key, publish, read, save, separate, sha
from .raster import isolated
from .report import html
from .validate import compare


def edit(page, stream, regions):
    operations = [r for r in regions if "range" in r]
    if operations and all(r.get("stream_ref") for r in operations):
        detach(page, {r["stream_ref"] for r in operations})
    else:
        apply(page, stream, [r["range"] for r in operations])
    for r in regions:
        if "xref" in r:
            page.delete_annot(page.load_annot(r["xref"]))
        if r["method"] == "raster":
            isolated(page, r["rect"], True)


def summary(manifest, folder):
    return {
        k: manifest[k]
        for k in (
            "source",
            "output",
            "input_sha256",
            "output_sha256",
            "state",
            "checks_passed",
            "manual_review",
            "processed",
            "duration",
        )
    } | {"report": str(folder / "review.html"), "candidates": len(manifest["regions"])}


def process(src, out, work, profile, grants, action="sanitize", dry=False):
    start = time.monotonic()
    src = check(src)
    work = check(work, True)
    if out:
        out = check(out, True)
        if out.suffix.lower() != ".pdf":
            raise ValueError("Expected .pdf output")
    separate(src, work, *([out] if out else []))
    info = preflight(src)
    digest = info["checksum"]
    grant = grants.get(digest, {}) if action != "detect" else {}
    subject = {
        "source": str(src),
        "output": str(out) if out else None,
        "input_sha256": digest,
        "engine": VERSION,
        "profile": profile,
        "source_url": grant.get("url", ""),
        "source_attribution": grant.get("attribution", ""),
        "authorization": grant,
    }
    folder = check(work / key(subject), True)
    manifest_path = check(folder / "manifest.json", True)
    report = check(folder / "review.html", True)
    if action == "verify" and not manifest_path.exists():
        raise ValueError(
            "No matching run. Repeat original paths, profile and authorization"
        )
    if manifest_path.exists():
        previous = read(manifest_path)
        if (
            any(previous[k] != v for k, v in subject.items())
            or not report.exists()
            or previous["html_sha256"] != sha(report)
        ):
            raise ValueError("Changed private evidence")
        if out and out.exists() and previous["output_sha256"] != sha(out):
            raise ValueError("Output checksum mismatch")
        if action == "verify" and not out.exists():
            raise ValueError("Missing derived PDF")
        if action != "verify" and (not out or out.exists()):
            return summary(previous, folder) | {"resumed": True}
    elif out and out.exists():
        raise ValueError("Refusing to overwrite existing output")
    regions = []
    selected = set(grant.get("ids", []))
    with fitz.open(src) as original, fitz.open(src) as result, src.open("rb") as f:
        reader = PdfReader(f, strict=True)
        for p in original:
            stream = reader.pages[p.number].get_contents()
            entries = detect(original, p, stream, profile, digest)
            accepted = []
            for r in entries:
                r["status"] = "review"
                if r["id"] not in selected:
                    r["reason"] = r["reason"] or "No specific authorization"
                elif not r["reason"]:
                    try:
                        with fitz.open(src) as trial:
                            edit(trial[p.number], stream, [*accepted, r])
                            compare(p, trial[p.number], [*accepted, r])
                    except (ValueError, RuntimeError) as e:
                        r["reason"] = "Unsafe edit retained: " + str(e)
                    else:
                        r["status"] = "processed"
                        accepted.append(r)
            if accepted:
                edit(result[p.number], stream, accepted)
            regions.extend(entries)
        if selected - {r["id"] for r in regions}:
            raise ValueError("Stale candidate IDs. Detect again")
        processed = [r for r in regions if r["status"] == "processed"]
        if dry:
            return {
                "dry_run": True,
                "source": str(src),
                "candidates": len(regions),
                "eligible": len(processed),
            }
        payload = (
            result.tobytes(garbage=1, deflate=False, no_new_id=True)
            if processed
            else src.read_bytes()
        )
        with tempfile.TemporaryDirectory() as tmp:
            stage = Path(tmp) / "candidate.pdf"
            stage.write_bytes(payload)
            proof = preflight(stage)
            if action == "verify":
                if sha(out) != proof["checksum"]:
                    raise ValueError("Deterministic replay differs from output")
                stage = out
            with fitz.open(stage) as derived:
                if len(derived) != len(original):
                    raise ValueError("Page count changed")
                checks = [
                    compare(
                        p,
                        derived[p.number],
                        [r for r in processed if r["page"] == p.number + 1],
                    )
                    for p in original
                ]
                if sha(src) != digest or sha(stage) != proof["checksum"]:
                    raise ValueError("Input or result changed")
                record = subject | {
                    "metadata": info,
                    "output_sha256": proof["checksum"] if out else None,
                    "regions": [
                        {k: v for k, v in r.items() if k != "removed"} for r in regions
                    ],
                    "pages": checks,
                    "processed": len(processed),
                    "state": "no candidates detected"
                    if not regions
                    else "processed"
                    if processed
                    else "unchanged — review required",
                    "checks_passed": True,
                    "manual_review": True,
                    "academic_verification": False,
                    "timestamp": datetime.now(UTC).isoformat(),
                    "duration": round(time.monotonic() - start, 3),
                }
                if action == "verify":
                    if any(
                        previous[k] != record[k]
                        for k in (
                            "regions",
                            "pages",
                            "output_sha256",
                            "processed",
                            "metadata",
                            "checks_passed",
                            "manual_review",
                        )
                    ):
                        raise ValueError("Manifest replay mismatch")
                    return summary(record, folder) | {"replayed": True}
                if not manifest_path.exists():
                    # Commit evidence before output so interruption can resume without clobbering files.
                    work.mkdir(parents=True, exist_ok=True)
                    with tempfile.TemporaryDirectory(dir=work) as td:
                        staged = Path(td) / "report"
                        staged.mkdir()
                        with (staged / "review.html").open(
                            "w", encoding="utf8"
                        ) as writer:
                            html(writer, original, derived, record)
                        record["html_sha256"] = sha(staged / "review.html")
                        save(staged / "manifest.json", record)
                        if folder.exists():
                            raise ValueError("Occupied report path")
                        staged.rename(folder)
                elif previous["output_sha256"] != record["output_sha256"]:
                    raise ValueError("Changed replay. Use fresh workspace")
                if out:
                    publish(out, payload)
                return summary(record, folder)
