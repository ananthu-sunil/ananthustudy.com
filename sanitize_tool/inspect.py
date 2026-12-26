from content_tool.inspection import inspect


def preflight(path):
    if not path.is_file() or path.suffix.lower() != ".pdf":
        raise ValueError("Expected an existing PDF")
    if path.stat().st_size > 24 * 1048576:
        raise ValueError("24 MiB limit")
    info = inspect(path)
    if info["quality"] == "invalid":
        raise ValueError("M4 quarantine: " + info["reason"])
    return info
