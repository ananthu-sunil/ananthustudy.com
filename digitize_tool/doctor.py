"""Executed environment checks for the digitization engine.

Every result comes from running something (an import, a subprocess, a browser
launch, a file write), never from the presence of a path or variable. Doctor
only reports remediation text. It never changes PATH, execution policy or any
other system setting.
"""

import importlib
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from .config import ocr_languages

PACKAGES = ["fitz", "cv2", "numpy", "playwright", "fontTools", "defusedxml", "pypdf"]
TESSERACT_DIRS = [
    r"C:\Program Files\Tesseract-OCR",
    r"C:\Program Files (x86)\Tesseract-OCR",
]
SAMPLE_TEXT = "Physics \u0d2d\u0d57\u0d24\u0d3f\u0d15\u0d36\u0d3e\u0d38\u0d4d\u0d24\u0d4d\u0d30\u0d02"
PIP = "& $py -m pip install -r digitize_tool/requirements.txt"


def result(name, ok, detail, fix="", mandatory=True):
    return {
        "name": name,
        "ok": bool(ok),
        "detail": str(detail),
        "fix": "" if ok else fix,
        "mandatory": mandatory,
    }


def attempt(name, fix, func, mandatory=True):
    """Run func() -> detail; any exception becomes a failed check."""
    try:
        return result(name, True, func(), fix, mandatory)
    except Exception as e:  # noqa: BLE001 - doctor never raises
        return result(name, False, str(e) or type(e).__name__, fix, mandatory)


def run_command(args, timeout=20):
    p = subprocess.run(
        args, capture_output=True, text=True, timeout=timeout, check=False
    )
    out = (p.stdout or "") + (p.stderr or "")
    if p.returncode != 0:
        raise RuntimeError(
            args[0] + " exited with " + str(p.returncode) + ": " + out.strip()
        )
    return out


def find_tesseract():
    """Return (path, on_path). Off-PATH installs are found but flagged."""
    found = shutil.which("tesseract")
    if found:
        return found, True
    for d in TESSERACT_DIRS:
        candidate = Path(d) / "tesseract.exe"
        if candidate.is_file():
            return str(candidate), False
    return None, False


def python_check():
    v = sys.version_info[:2]
    if v not in {(3, 12), (3, 13)}:
        raise RuntimeError("Python " + ".".join(map(str, v)) + " is not 3.12 or 3.13")
    return sys.version.split()[0]


def node_check():
    return run_command(["node", "--version"]).strip()


def packages_check():
    missing = []
    for name in PACKAGES:
        try:
            importlib.import_module(name)
        except Exception:  # noqa: BLE001 - any import failure counts
            missing.append(name)
    if missing:
        raise RuntimeError("Cannot import: " + ", ".join(missing))
    return "imported " + ", ".join(PACKAGES)


def tesseract_checks(langs):
    path, on_path = find_tesseract()
    hint = (
        "Install Tesseract 5 (UB Mannheim build) to C:\\Program Files\\Tesseract-OCR, "
        "then for this session only run: "
        "$env:Path = 'C:\\Program Files\\Tesseract-OCR;' + $env:Path"
    )
    if path and not on_path:
        hint = (
            "Tesseract found at "
            + path
            + " but not on PATH. For this session only run: $env:Path = '"
            + str(Path(path).parent)
            + ";' + $env:Path (doctor does not change PATH)"
        )
    version = attempt(
        "tesseract",
        hint,
        lambda: _tesseract_version(path, on_path),
    )
    needed = ["eng", "osd"] + (["mal"] if "ml" in langs else [])
    if not version["ok"]:
        return [version] + [
            result(n, False, "Tesseract unavailable", hint) for n in needed
        ]
    try:
        listed = set(run_command([path, "--list-langs"]).split())
        error = ""
    except Exception as e:  # noqa: BLE001
        listed, error = set(), str(e)
    rows = [version]
    for n in needed:
        ok = n in listed
        rows.append(
            result(
                n,
                ok,
                "listed" if ok else (error or "not listed by tesseract --list-langs"),
                "Copy "
                + n
                + ".traineddata from https://github.com/tesseract-ocr/tessdata into "
                "the tessdata folder next to tesseract.exe",
            )
        )
    return rows


def _tesseract_version(path, on_path):
    if not path:
        raise RuntimeError(
            "tesseract not found on PATH or in C:\\Program Files\\Tesseract-OCR"
        )
    version = run_command([path, "--version"]).splitlines()[0].strip()
    if not on_path:
        raise RuntimeError(version + " found at " + path + " but not on PATH")
    return version + " at " + path


def fonts_check():
    from .render import MASTER, fonts

    directory = os.getenv("DIGITIZE_FONTS", "")
    fonts.cache_clear()
    fonts(directory)
    return "all " + str(len(MASTER["fonts"])) + " fonts present with expected identity"


def chromium_check():
    import fitz
    from playwright.sync_api import sync_playwright

    from .render import fonts

    css, _, _ = fonts(os.getenv("DIGITIZE_FONTS", ""))
    html = (
        "<!doctype html><meta charset=utf-8><style>"
        + css
        + "body{font-family:Exam}.k{font-family:Kerala}</style>"
        + "<p>Offline bilingual page</p><p class=k>"
        + SAMPLE_TEXT
        + "</p>"
    )
    with sync_playwright() as pw:
        browser = pw.chromium.launch(
            executable_path=os.getenv("DIGITIZE_CHROMIUM") or None
        )
        try:
            page = browser.new_page(offline=True)
            page.set_content(html)
            page.evaluate("Promise.all(Array.from(document.fonts,f=>f.load()))")
            pdf = page.pdf()
        finally:
            browser.close()
    with fitz.open(stream=pdf, filetype="pdf") as d:
        names = {f[3] for p in d for f in p.get_fonts()}
    if not any("NotoSerifMalayalam" in n for n in names):
        raise RuntimeError(
            "Malayalam font not embedded; found " + ", ".join(sorted(names))
        )
    return "rendered offline PDF; embedded " + ", ".join(sorted(names))


def writable(directory):
    directory = Path(directory)
    while not directory.exists() and directory != directory.parent:
        directory = directory.parent
    with tempfile.NamedTemporaryFile(dir=directory):
        pass
    return "writable: " + str(directory)


def checks(langs, work=None):
    langs = tuple(langs)
    ocr_languages(langs)
    work = Path(work) if work else Path.home() / ".digitization"
    rows = [
        attempt(
            "python",
            "Create the environment with: py -3.13 -m venv $HOME\\ExamReview\\venv",
            python_check,
        ),
        attempt(
            "node",
            "Install Node.js 24 from https://nodejs.org and reopen the terminal",
            node_check,
        ),
        attempt("packages", PIP, packages_check),
    ]
    rows += tesseract_checks(langs)
    rows.append(
        attempt(
            "fonts",
            "Place the exact font files listed in digitize_tool/master.json in a "
            "private folder, then for this session: $env:DIGITIZE_FONTS = '<folder>'",
            fonts_check,
        )
    )
    rows.append(
        attempt(
            "chromium",
            "Run: & $py -m playwright install chromium (fonts must also pass; "
            "DIGITIZE_CHROMIUM must point to a working chrome.exe if set)",
            chromium_check,
        )
    )
    rows.append(
        attempt(
            "temp",
            "Make the temp directory writable or set $env:TEMP to a writable folder",
            lambda: writable(tempfile.gettempdir()),
        )
    )
    rows.append(
        attempt(
            "workspace",
            "Choose a --work folder whose parent you can write to",
            lambda: writable(work if work.exists() else work.parent),
        )
    )
    return rows


def run(langs, work=None):
    rows = checks(langs, work)
    failed = [r for r in rows if r["mandatory"] and not r["ok"]]
    return (2 if failed else 0), rows
