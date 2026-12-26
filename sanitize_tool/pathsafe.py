import hashlib
import json
import os
import stat
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def check(path, private=False):
    p = Path(path)
    if ".." in p.parts:
        raise ValueError("Use absolute paths without traversal")
    for part in (p, *p.absolute().parents):
        if part.is_symlink() or (
            part.exists()
            and getattr(part.lstat(), "st_file_attributes", 0)
            & stat.FILE_ATTRIBUTE_REPARSE_POINT
        ):
            raise ValueError("Links and reparse points prohibited")
    p = p.resolve()
    if private and (p.is_relative_to(ROOT) or ROOT.is_relative_to(p)):
        raise ValueError("Choose private output outside checkout")
    if os.name == "nt" and any(":" in k or k.endswith((" ", ".")) for k in p.parts[1:]):
        raise ValueError("Unsafe Windows name")
    return p


def separate(*paths):
    for i, a in enumerate(paths):
        for b in paths[i + 1 :]:
            if a.is_relative_to(b) or b.is_relative_to(a):
                raise ValueError("Separate input, output and work paths")


def sha(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def key(obj):
    return hashlib.sha256(
        json.dumps(obj, sort_keys=True, allow_nan=False).encode()
    ).hexdigest()


def read(path):
    if check(path).stat().st_size > 4000000:
        raise ValueError("Oversized JSON")
    return json.loads(path.read_text("utf-8-sig"))


def publish(path, payload):
    """Install a complete new file only. A competing writer must never lose."""
    check(path, True)
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as f:
        temp = Path(f.name)
        try:
            f.write(payload)
            f.flush()
            os.fsync(f.fileno())
        except BaseException:
            f.close()
            temp.unlink()
            raise
    try:
        os.link(temp, path)
    finally:
        temp.unlink()


def save(path, obj):
    publish(path, json.dumps(obj, indent=2, allow_nan=False).encode())
