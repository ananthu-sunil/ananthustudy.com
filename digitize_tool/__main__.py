import argparse
import json
import os
import subprocess
import sys
import tempfile
from datetime import UTC, datetime
from pathlib import Path

from content_tool.inspection import inspect
from content_tool.inventory import encode
from content_tool.metadata import ROOT

from .config import guard, resolve
from .extract import digest, extract
from .render import fonts, render
from .review import fingerprint, load, verify, write
from .sample import sample


def private(path):
    if path.is_symlink() or path.resolve().is_relative_to(ROOT):
        raise ValueError("Use a private directory outside the checkout")
    return path.resolve()


def safe_work(w):
    if w.exists() and any(p.is_symlink() for p in w.rglob("*")):
        raise ValueError("No symlinks in private workspace")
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


def process(a, w, path, out, action):
    if action == "inspect":
        return inspect(path, a.mb, a.pages)
    langs = resolve(
        getattr(a, "question_languages", None), getattr(a, "lang", None)
    )
    safe_work(w)
    if action == "sample":
        if (w / "document.json").exists():
            raise ValueError("Choose fresh sample directory")
        write(w, "document", sample(langs))
    if action in ("extract", "batch"):
        key = digest(path)
        if (w / "document.json").exists():
            existing = load(w, "document")
            guard(existing, langs)
            if existing["source"].get("checksum") != key:
                raise ValueError("Use a new workspace per source version")
        else:
            row = None
            if a.state:
                row = next(
                    (
                        r
                        for r in json.loads(a.state.read_text("utf8"))[
                            "records"
                        ].values()
                        if r["checksum"] == key
                    ),
                    None,
                )
            doc = extract(path, w, langs, a.pixels, a.mb, a.pages, row)
            write(w, "extraction", doc)
            write(w, "document", doc)
        if action == "batch" and out.exists() and verify(w, out, langs)["rendered"]:
            return load(w, "academic")
    if action in ("render", "sample", "batch"):
        return produce(w, out, langs)
    if action == "correct":
        if not a.corrections:
            raise ValueError("Provide --corrections pointing to edited review copy")
        doc = load(w, "document")
        guard(doc, langs)
        changes = json.loads(a.corrections.read_text("utf8"))
        seen = set()
        for r in changes:
            patch = r.get("corrected")
            if patch is None:
                continue
            index = r["index"]
            if (
                index < 0
                or index in seen
                or r["id"] != doc["source"].get("checksum", "synthetic")
                or doc["blocks"][index] != r["value"]
            ):
                raise ValueError("Stale or invalid correction")
            seen.add(index)
            if not isinstance(patch, dict) or set(patch) - {
                "text",
                "math",
                "asset",
                "table",
                "parts",
                "options",
                "score",
                "number",
                "kind",
                "unresolved",
                "printed_number",
                "status",
            }:
                raise ValueError("Use a block correction object")
            doc["blocks"][index].update(patch)
        write(w, "document", doc)
        return {"updated": len(seen)}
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
        return {
            "fonts": fonts(os.getenv("DIGITIZE_FONTS", ""))[2],
            "languages": subprocess.check_output(
                ["tesseract", "--list-langs"], timeout=10, text=True
            ),
            "chromium": os.getenv("DIGITIZE_CHROMIUM", "Playwright managed"),
        }
    w = private(a.work)
    path = a.input
    if a.action in ("batch", "extract", "inspect"):
        if not path or path.is_symlink() or not path.exists():
            raise ValueError("Supply valid --input")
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
            if p.is_symlink() or not p.resolve().is_relative_to(path):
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
    parser = argparse.ArgumentParser()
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
        ],
    )
    for k in ["input", "output", "inbox", "state", "corrections"]:
        parser.add_argument("--" + k, type=Path)
    parser.add_argument("--work", type=Path, default=Path.home() / ".digitization")
    parser.add_argument(
        "--question-languages",
        default=None,
        help="Question languages: en (default) or en,ml",
    )
    parser.add_argument(
        "--lang", default=None, help=argparse.SUPPRESS
    )  # alias for the OCR string of the mode; must agree
    parser.add_argument("--reviewer")
    for name, default in [("pixels", 2400), ("mb", 24), ("pages", 120)]:
        parser.add_argument("--" + name, type=int, default=default)
    parser.add_argument("--dry-run", action="store_true")
    try:
        a = parser.parse_args()

        r = run(a)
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
