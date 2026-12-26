import os
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from uuid import uuid4

from .engine import process
from .pathsafe import check, save, separate, sha


def job(args):
    try:
        return process(*args)
    except Exception as e:  # noqa: BLE001 - quarantine one document
        return {"source": str(args[0]), "error": str(e)}


def batch(src, out, work, profile, grants, dry):
    src = check(src)
    out = check(out, True)
    work = check(work, True)
    separate(src, out, work)
    if not src.is_dir():
        raise ValueError("Provide input directory")
    start = time.monotonic()
    results = []
    jobs = []
    seen = {}
    for root, dirs, files in os.walk(src):
        from pathlib import Path

        for directory in sorted(dirs):
            try:
                check(Path(root) / directory)
            except ValueError as e:
                dirs.remove(directory)
                results.append({"source": str(Path(root) / directory), "error": str(e)})
        dirs.sort()
        for name in sorted(files):
            p = Path(root) / name
            if p.suffix.lower() != ".pdf":
                continue
            try:
                check(p)
                if not p.is_file() or p.stat().st_size > 24 * 1048576:
                    raise ValueError("File type or size")
                digest = sha(p)
                if digest in seen:
                    results.append({"source": str(p), "duplicate": seen[digest]})
                    continue
                seen[digest] = str(p)
                jobs.append(
                    (
                        p,
                        out / p.relative_to(src).parent / (digest + ".pdf"),
                        work,
                        profile,
                        {digest: grants[digest]} if digest in grants else {},
                        "sanitize",
                        dry,
                    )
                )
            except (OSError, ValueError) as e:
                results.append({"source": str(p), "error": str(e)})
    with ProcessPoolExecutor(max_workers=profile["workers"]) as pool:
        for i, row in enumerate(pool.map(job, jobs), 1):
            print(f"{i}/{len(jobs)}", file=sys.stderr)
            results.append(row)
    report = {
        "total": len(results),
        "processed": sum("checks_passed" in r for r in results),
        "unchanged": sum(r.get("processed") == 0 for r in results),
        "review": sum(bool(r.get("manual_review")) for r in results),
        "failed": sum("error" in r for r in results),
        "duplicates": sum("duplicate" in r for r in results),
        "duration": round(time.monotonic() - start, 3),
        "files": results,
        "dry_run": dry,
    }
    if not dry:
        save(work / ("batch-" + uuid4().hex + ".json"), report)
    return report
