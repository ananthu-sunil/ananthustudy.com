import argparse
import hashlib
import json
import sys
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path
from zipfile import BadZipFile

from .inspection import inspect
from .inventory import atomic, encode, export, read
from .metadata import ACADEMIC, FIELDS, ROOT, normalized, parse, validate
from .publication import eligible, publish, seal


def now():
    return datetime.now(UTC).isoformat(timespec="seconds")


def scan(root, records, limits, force=False):
    seen = set()
    for path in sorted(root.rglob("*")):
        if path.suffix.lower() != ".pdf" or not path.is_file():
            continue
        if path.is_symlink() or not path.resolve().is_relative_to(root):
            raise ValueError("unsafe input link")
        name = path.relative_to(root).as_posix()
        key = "r-" + hashlib.sha256(name.encode()).hexdigest()[:24]
        seen.add(key)
        prior = records.get(key)
        stamp = [path.stat().st_size, path.stat().st_mtime_ns, *limits]
        if prior and prior.get("stamp") == stamp and not force:
            continue
        check = inspect(path, *limits)
        if prior and all(prior[k] == v for k, v in check.items()):
            prior["stamp"] = stamp
            continue
        r = dict.fromkeys(FIELDS, "")
        r.update(parse(name))
        r.update(
            check,
            id=key,
            filename=name,
            stamp=stamp,
            added=prior["added"] if prior else now(),
            updated=now(),
            status="discovered",
        )
        if prior:
            r["notes"] = "Changed version. Prior checksum " + prior["checksum"]
        records[key] = r
    for k, r in records.items():
        if k not in seen:
            r.update(quality="invalid", reason="missing input", stamp=[], seal="")


def classify(rows):
    def academic(r):
        return tuple(r[k] for k in ACADEMIC if k != "streams")

    hashes = Counter(r["checksum"] for r in rows)
    combos = Counter(academic(r) for r in rows)
    for r in rows:
        r["normalized"] = normalized(r)
        r["duplicate"] = (
            "exact"
            if r["checksum"] and hashes[r["checksum"]] > 1
            else "conflict"
            if all(academic(r)) and combos[academic(r)] > 1
            else ""
        )
        if r["quality"] == "invalid":
            r["status"] = "quarantined"
        elif r["decision"] == "reject" or r["rights"] == "denied":
            r["status"] = "rejected"
        else:
            try:
                validate(r)
            except ValueError:
                r["status"] = "pending metadata review"
            else:
                if r.get("seal") != seal(r) or r["duplicate"] and not r["notes"]:
                    r["status"] = "pending rights verification"
        if r["status"] not in ("approved", "published"):
            r.pop("seal", None)
    keys = {
        r["paper_id"]
        for r in rows
        if r["type"] == "answer-key"
        and r["status"] in ("approved", "published")
        and r["rights"] == "verified"
    }
    for r in rows:
        r["answer_key"] = "yes" if r["id"] in keys else "no"


def run(a):
    root = a.input.resolve(strict=True)
    work = a.work.resolve()
    output = a.output.resolve()
    if (
        not root.is_dir()
        or root == work
        or work.is_relative_to(root)
        or root.is_relative_to(work)
        or work.is_relative_to(output / "public")
        or work.is_relative_to(ROOT / "public")
        or root.is_relative_to(output / "public")
        or root.is_relative_to(ROOT / "public")
        or root.is_relative_to(output / ".content-rollback")
        or work.is_relative_to(output / ".content-rollback")
        or output.is_relative_to(work)
        or output.is_relative_to(root)
    ):
        raise ValueError("separate input, private workspace and release directories")
    if min(a.mb, a.pages, a.objects) < 1:
        raise ValueError("invalid limits")
    if work.exists() and any(f.is_symlink() for f in work.iterdir()):
        raise ValueError("unsafe workspace")
    db = work / "state.json"
    state = (
        json.loads(db.read_text("utf8"))
        if db.exists()
        else {"root": str(root), "records": {}}
    )
    if state["root"] != str(root):
        raise ValueError("workspace belongs to another input tree")
    records = state["records"]
    if a.action in ("scan", "validate", "publish", "manifest"):
        scan(root, records, [a.mb, a.pages, a.objects], a.action != "scan")
    if a.action == "normalize":
        if not a.inventory:
            raise ValueError("provide --inventory")
        for key, patch in read(a.inventory, records):
            r = records[key]
            if any(r[k] != v for k, v in patch.items()):
                r.update(patch, updated=now(), seal="")
    rows = list(records.values())
    classify(rows)
    if a.action == "approve":
        if not a.ids:
            raise ValueError("explicit IDs required")
        for key in a.ids:
            r = records[key]
            eligible(r)
            if r.get("seal") != seal(r):
                r.update(status="approved", seal=seal(r), updated=now())
        classify(rows)
    if a.action in ("manifest", "publish"):
        items = publish(output, rows, root, a.dry_run or a.action == "manifest")
        if a.action == "publish":
            for item in items:
                records[item["id"]]["status"] = "published"
        if not a.dry_run:
            work.mkdir(parents=True, exist_ok=True)
            atomic(work / "preview.json", encode(items))
    report = {
        "action": a.action,
        "dry_run": a.dry_run,
        "counts": dict(Counter(r["status"] for r in rows)),
        "duplicates": [
            {
                "id": r["id"],
                "kind": r["duplicate"],
                "checksum": r["checksum"],
                "normalized": r["normalized"],
            }
            for r in rows
            if r["duplicate"]
        ],
        "quarantine": {r["id"]: r["reason"] for r in rows if r["quality"] == "invalid"},
    }
    if not a.dry_run:
        work.mkdir(parents=True, exist_ok=True)
        atomic(db, encode(state))
        atomic(work / "report.json", encode(report))
        export(work, rows)
        with (work / "events.jsonl").open("ab") as log:
            log.write(
                encode({"time": now(), "action": a.action, "counts": report["counts"]})
            )
    print(json.dumps(report))
    return report


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "action",
        choices=["scan", "validate", "normalize", "approve", "manifest", "publish"],
    )
    parser.add_argument("ids", nargs="*")
    for name in ("input", "work"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--inventory", type=Path)
    parser.add_argument("--output", type=Path, default=ROOT)
    parser.add_argument("--dry-run", action="store_true")
    for key, value in [("mb", 24), ("pages", 120), ("objects", 30000)]:
        parser.add_argument("--" + key, type=int, default=value)
    try:
        run(parser.parse_args())
    except (ValueError, OSError, KeyError, TypeError, BadZipFile) as e:
        print(json.dumps({"error": str(e)}), file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
