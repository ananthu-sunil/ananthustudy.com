import argparse
import json
import subprocess
import sys
from importlib.metadata import version
from pathlib import Path

from .config import grants, profile
from .pathsafe import check


def doctor(settings):
    if sys.version_info[:2] not in [(3, 12), (3, 13)]:
        raise ValueError("Use Python 3.12 or 3.13")
    import fitz

    from .validate import pixels

    pins = {}
    for file in [
        Path(__file__).with_name("requirements.txt"),
        Path(__file__).resolve().parents[1] / "content_tool" / "requirements.txt",
    ]:
        for line in file.read_text().splitlines():
            if "==" in line:
                k, v = line.split("==")
                if version(k) != v:
                    raise ValueError("Reinstall pinned " + line)
                pins[k] = v
    with fitz.open() as d:
        p = d.new_page()
        p.insert_text((40, 40), "Academic preservation")
        if not pixels(p).size:
            raise ValueError("Renderer failed")
    try:
        packs = subprocess.check_output(
            ["tesseract", "--list-langs"], timeout=10, text=True
        ).splitlines()
    except (OSError, subprocess.SubprocessError):
        packs = []
    if settings["ocr"] and "eng" not in packs:
        raise ValueError("Install Tesseract with English data or disable OCR")
    return {"dependencies": pins, "optional_english_ocr": "eng" in packs}


def main():
    cli = argparse.ArgumentParser(
        description="Private PDF preservation. Outputs must be outside checkout. Every result requires review."
    )
    cli.add_argument(
        "action", choices=["doctor", "inspect", "detect", "sanitize", "verify", "batch"]
    )
    for arg in ["input", "output", "work", "profile", "authorization"]:
        cli.add_argument("--" + arg, type=Path)
    cli.add_argument("--dry-run", action="store_true")
    cli.add_argument(
        "--json", action="store_true", help="Compact JSON instead of indented JSON"
    )
    a = cli.parse_args()
    try:
        settings = profile(a.profile)
        auth = grants(a.authorization)
        if a.action == "doctor":
            result = doctor(settings)
        else:
            from .batch import batch
            from .engine import process
            from .inspect import preflight

            if not a.input:
                raise ValueError("Supply --input")
            if a.action == "inspect":
                result = preflight(check(a.input))
            else:
                if not a.work or (not a.output and a.action != "detect"):
                    raise ValueError("Supply --work and --output (except detect)")
                if a.action == "detect" and a.output:
                    raise ValueError("Detect never writes PDFs")
                if a.action == "verify" and a.dry_run:
                    raise ValueError("Verify requires a completed run")
                if a.action == "batch":
                    result = batch(a.input, a.output, a.work, settings, auth, a.dry_run)
                else:
                    result = process(
                        a.input, a.output, a.work, settings, auth, a.action, a.dry_run
                    )
        print(json.dumps(result, indent=None if a.json else 2))
        return 2 if result.get("failed") else 0
    except Exception as e:  # noqa: BLE001 - CLI boundary
        print(json.dumps({"error": str(e)}), file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
