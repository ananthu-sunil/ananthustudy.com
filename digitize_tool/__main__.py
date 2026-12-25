import argparse
import json
import os
import sys
import tempfile
from datetime import UTC, datetime
from pathlib import Path

from content_tool.inspection import inspect
from content_tool.inventory import encode
from content_tool.metadata import ROOT

from . import doctor
from .benchmark import benchmark
from .config import guard, resolve
from .extract import digest, extract
from .pathsafe import is_link, reject_links
from .render import render
from .review import apply_corrections, fingerprint, load, verify, walk, write
from .sample import sample


def private(path):
    reject_links(path)
    if path.resolve().is_relative_to(ROOT):
        raise ValueError("Use a private directory outside the checkout")
    return path.resolve()


def safe_work(w):
    reject_links(w, beneath=True)
    w.mkdir(parents=True, exist_ok=True)


def produce(w, out, langs=None):
    doc = load(w, "document")
    if langs is not None:
        guard(doc, langs)
    stamp = fingerprint(doc, w)
    out.parent.mkdir(parents=True, exist_ok=True)
    if out.suffix.lower() != ".pdf":
        raise ValueError("Expected PDF output")
    if out.exists() and (
        not (w / "typography.json").exists()
        or load(w, "typography")["sha256"] != digest(out)
    ):
        raise ValueError("Refusing to overwrite unrelated file")
    with tempfile.TemporaryDirectory(dir=out.parent) as stage:
        temp = Path(stage) / "draft.pdf"
        result = render(doc, w, temp)
        if inspect(temp)["quality"] == "invalid":
            raise ValueError("M4 rejected reconstructed PDF")
        os.replace(temp, out)
    write(w, "typography", result | {"input": stamp})
    return verify(w, out, langs)


def ingest(a, w, path, langs):
    key = digest(path)
    if (w / "document.json").exists():
        existing = load(w, "document")
        guard(existing, langs)
        if existing["source"].get("checksum") != key:
            raise ValueError("Use a new workspace per source version")
        return
    row = None
    if a.state:
        row = next(
            (
                r
                for r in json.loads(a.state.read_text("utf8"))["records"].values()
                if r["checksum"] == key
            ),
            None,
        )
    doc = extract(path, w, langs, a.pixels, a.mb, a.pages, row)
    write(w, "extraction", doc)
    write(w, "document", doc)


def convert(a, w, path, out, langs):
    """Run inspect, extract, render and verify. Never signs off or hands off."""
    quality = inspect(path, a.mb, a.pages)["quality"]
    render_error = None
    try:
        report = produce(w, out, langs)
    except Exception as e:  # noqa: BLE001 - keep reports when rendering fails
        render_error = str(e)
        report = verify(w, out, langs)
    doc = load(w, "document")
    meta = doc["meta"]
    typo = load(w, "typography") if (w / "typography.json").exists() else {}
    rendered = report["rendered"]
    review = load(w, "review")
    figures = sum(
        1
        for q in doc["blocks"]
        for n in walk(q)
        if n.get("kind") in ("figure", "diagram", "graph")
        and (n.get("unresolved") or not n.get("asset"))
    ) + sum(
        "figure" in str(r["reason"]).lower() and "assign" in str(r["reason"]).lower()
        for r in review
    )
    summary = {
        "source": path.name,
        "subject": meta.get("subject"),
        "class": meta.get("class"),
        "examination": meta.get("examination") or meta.get("month"),
        "year": meta.get("year"),
        "source_pages": doc["source"].get("pages"),
        "generated_pages": typo.get("pages") if rendered else None,
        "questions": report["questions"],
        "maximum_attainable": report["optional_maximum"],
        "math_review": sum("mathematics" in str(r["reason"]).lower() for r in review),
        "uncertain_figures": figures,
        "structural_errors": len(report["structural_errors"]),
        "manual_review": len(review),
        "output": str(out) if rendered else None,
        "status": report["state"],
        "render_error": render_error,
        "input_quality": quality,
    }
    if render_error:
        summary["failed"] = 1
    return summary


def process(a, w, path, out, action):
    if action == "inspect":
        return inspect(path, a.mb, a.pages)
    langs = resolve(getattr(a, "question_languages", None), getattr(a, "lang", None))
    if action == "benchmark":
        guard(load(w, "document"), langs)
        sources = [path] if path else []
        return benchmark(w, a.expect_questions, a.expect_maximum, sources)
    safe_work(w)
    if action == "sample":
        if (w / "document.json").exists():
            raise ValueError("Choose fresh sample directory")
        write(w, "document", sample(langs))
    if action in ("extract", "batch", "convert"):
        ingest(a, w, path, langs)
        if action == "batch" and out.exists() and verify(w, out, langs)["rendered"]:
            return load(w, "academic")
    if action == "convert":
        return convert(a, w, path, out, langs)
    if action in ("render", "sample", "batch"):
        return produce(w, out, langs)
    if action == "correct":
        if not a.corrections:
            raise ValueError("Provide --corrections pointing to edited review copy")
        doc = load(w, "document")
        guard(doc, langs)
        changes = json.loads(a.corrections.read_text("utf8"))
        if not isinstance(changes, list):
            raise ValueError("Corrections must be a list of review items")
        updated = apply_corrections(doc, changes, w)
        write(w, "document", doc)
        return {"updated": updated}
    report = verify(w, out, langs)
    if action == "signoff":
        if not report["ready_for_review"] or not a.reviewer or not a.reviewer.strip():
            raise ValueError("Resolve blockers and provide --reviewer")
        write(
            w,
            "signoff",
            {
                "input": report["input"],
                "output": report["output"],
                "reviewer": a.reviewer,
                "time": datetime.now(UTC).isoformat(),
            },
        )
        return verify(w, out, langs)
    if action == "handoff":
        if not report["ready_for_ingestion"] or not a.inbox:
            raise ValueError(
                "Requires academic signoff, rights evidence and private --inbox"
            )
        inbox = private(a.inbox)
        inbox.mkdir(parents=True, exist_ok=True)
        target = inbox / (report["output"] + ".pdf")
        import hashlib

        payload = out.read_bytes()
        if hashlib.sha256(payload).hexdigest() != report["output"]:
            raise ValueError("Output changed")
        with target.open("xb") as f:
            f.write(payload)
        return {"candidate": str(target), "status": "requires independent M4 review"}
    return report


def run(a):
    if a.action == "doctor":
        code, rows = doctor.run(resolve(a.question_languages, a.lang), a.work)
        return {
            "checks": rows,
            "failed": sum(r["mandatory"] and not r["ok"] for r in rows),
            "exit": code,
        }
    w = private(a.work)
    path = a.input
    if a.action == "benchmark" and path:
        if not path.is_file():
            raise ValueError("--input must be the source PDF")
        reject_links(path)
        path = path.resolve()
    if a.action in ("batch", "extract", "inspect", "convert"):
        if not path or not path.exists():
            raise ValueError("Supply valid --input")
        reject_links(path)
        path = path.resolve()
        if a.action == "batch" and not path.is_dir():
            raise ValueError("Provide an input directory")
        if w.is_relative_to(path) or path.is_relative_to(w):
            raise ValueError("Separate work and source")
    out = (
        private(a.output)
        if a.output
        else w / ("draft.pdf" if a.action != "batch" else "drafts")
    )
    if path and (
        out.is_relative_to(path) or path.is_relative_to(out) and a.action == "batch"
    ):
        raise ValueError("Output overlaps source")
    if a.action != "batch":
        if a.dry_run:
            return {"action": a.action, "work": str(w)}
        return process(a, w, path, out, a.action)
    if not a.dry_run:
        safe_work(w)
    results = []
    seen = set()
    for p in sorted(path.rglob("*")):
        if p.suffix.lower() != ".pdf" or not p.is_file():
            continue
        entry = {"name": p.relative_to(path).as_posix()}
        try:
            if (
                is_link(p)
                or any(
                    is_link(q)
                    for q in p.parents
                    if q.is_relative_to(path) and q != path
                )
                or not p.resolve().is_relative_to(path)
            ):
                raise ValueError("unsafe input")
            key = digest(p)
            entry["sha256"] = key
            if key in seen:
                entry["duplicate"] = True
            elif not a.dry_run:
                entry.update(process(a, w / key, p, out / (key + ".pdf"), "batch"))
            seen.add(key)
        except Exception as e:  # noqa: BLE001 - isolate document failures and return JSON
            entry["error"] = str(e)
        results.append(entry)
        if not a.dry_run:
            with (w / "events.jsonl").open("ab") as log:
                log.write(encode(entry))
    if not a.dry_run:
        safe_work(w)
        write(w, "batch", results)
    return {"files": results, "failed": sum("error" in r for r in results)}


def main():
    parser = argparse.ArgumentParser(
        prog="python -m digitize_tool",
        description=(
            "Assisted private reconstruction of exam papers. Drafts can be wrong "
            "and always need human verification. Keep inputs, workspaces and "
            "outputs outside the repository; nothing generated is committed."
        ),
        epilog=(
            "Actions: doctor (check dependencies), inspect, extract, convert "
            "(inspect+extract+render+verify, never signs off), correct "
            '(--corrections; use "confirm": true to confirm a verified item), '
            "render, verify and report (write review.html), benchmark "
            "(--expect-questions, --expect-maximum), batch, signoff, handoff, "
            "sample. Exit codes: 0 success, 2 error or failed document, "
            "3 verify found the document not academically verified. "
            "Windows: scripts/setup-digitization.ps1; set DIGITIZE_FONTS and put "
            "Tesseract on PATH for the current session only. See "
            "docs/digitization.md."
        ),
    )
    parser.add_argument(
        "action",
        choices=[
            "doctor",
            "inspect",
            "extract",
            "correct",
            "render",
            "verify",
            "report",
            "batch",
            "signoff",
            "handoff",
            "sample",
            "convert",
            "benchmark",
        ],
    )
    for k in ["input", "output", "inbox", "state", "corrections"]:
        parser.add_argument("--" + k, type=Path)
    parser.add_argument("--work", type=Path, default=Path.home() / ".digitization")
    parser.add_argument(
        "--question-languages",
        default=None,
        help=(
            "Question languages: en (default, English only) or en,ml "
            "(reactivates dormant Malayalam processing; needs Tesseract mal). "
            "The cover is always bilingual. Only this option selects the mode."
        ),
    )
    parser.add_argument(
        "--lang", default=None, help=argparse.SUPPRESS
    )  # alias for the OCR string of the mode; must agree
    parser.add_argument("--reviewer")
    parser.add_argument("--expect-questions", type=int)
    parser.add_argument("--expect-maximum", type=str)
    for name, default in [("pixels", 2400), ("mb", 24), ("pages", 120)]:
        parser.add_argument("--" + name, type=int, default=default)
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--json", action="store_true", help="JSON summary for convert")
    try:
        a = parser.parse_args()

        r = run(a)
        if a.action == "convert" and not a.json and "source" in r:
            for k, v in r.items():
                print(f"{k}: {v}")
        else:
            print(json.dumps(r, ensure_ascii=True))
        return (
            2
            if r.get("failed") or r.get("quality") == "invalid"
            else 3
            if a.action == "verify" and not r["academically_verified"]
            else 0
        )
    except Exception as e:  # noqa: BLE001 - isolate document failures and return JSON
        print(json.dumps({"error": str(e)}), file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
