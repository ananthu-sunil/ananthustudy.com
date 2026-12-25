"""Link detection for private paths: symlinks, Windows junctions and reparse points."""

import os
import stat
from pathlib import Path


def is_link(path):
    """True for a symlink, junction or any other reparse point (the entry itself)."""
    path = Path(path)
    try:
        info = os.lstat(path)
    except OSError:
        return False
    attrs = getattr(info, "st_file_attributes", 0)
    return (
        stat.S_ISLNK(info.st_mode)
        or bool(attrs & getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0x400))
        or path.is_junction()
    )


def reject_links(path, beneath=False):
    """Refuse a path that is, or sits under, a link; optionally scan its contents.

    The path and everything beneath it are refused for any reparse point.
    Existing ancestors are refused only when they are symlinks or junctions, so
    cloud-synced folders that carry other reparse tags keep working.
    """
    path = Path(os.path.abspath(path))
    if is_link(path):
        raise ValueError(
            "Links, junctions and reparse points are not allowed: " + str(path)
        )
    for parent in path.parents:
        if parent != parent.parent and (parent.is_symlink() or parent.is_junction()):
            raise ValueError("Path passes through a link or junction: " + str(parent))
    if beneath and path.is_dir():
        for root, dirs, files in os.walk(path):
            for name in dirs + files:
                if is_link(Path(root) / name):
                    raise ValueError(
                        "Links, junctions and reparse points are not allowed: "
                        + str(Path(root) / name)
                    )
    return path
