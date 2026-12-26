import contextlib
import io
import json
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from . import doctor
from .__main__ import main

TESS = r"C:\fake\tesseract.exe"


def fake_run_command(langs=("eng", "osd", "mal"), node=True):
    def run(args, timeout=20):
        if args[0] == "node":
            if not node:
                raise FileNotFoundError("node not found")
            return "v24.0.0\n"
        if args[-1] == "--version":
            return "tesseract 5.4.0\n"
        if args[-1] == "--list-langs":
            return "List of available languages (3):\n" + "\n".join(langs) + "\n"
        raise AssertionError(args)

    return run


class DoctorBase(unittest.TestCase):
    """Heavy checks (imports, fonts, browser) are replaced by stubs unless a test
    overrides them, so each test isolates exactly one failure."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.work = Path(self.tmp.name) / "work"

    def patched(self, tesseract=(TESS, True), langs=("eng", "osd", "mal"), **over):
        stack = contextlib.ExitStack()
        stack.enter_context(
            mock.patch.object(doctor, "find_tesseract", return_value=tesseract)
        )
        stack.enter_context(
            mock.patch.object(
                doctor,
                "run_command",
                fake_run_command(langs, over.pop("node", True)),
            )
        )
        for name in ("python_check", "packages_check", "fonts_check", "chromium_check"):
            stack.enter_context(
                mock.patch.object(
                    doctor, name, over.pop(name, lambda: "ok"), create=False
                )
            )
        self.addCleanup(stack.close)
        return stack

    def rows(self, langs=("en",)):
        code, rows = doctor.run(langs, self.work)
        return code, {r["name"]: r for r in rows}


class MockedFailures(DoctorBase):
    def test_all_pass_exits_zero(self):
        self.patched()
        code, rows = self.rows(("en", "ml"))
        self.assertEqual(code, 0)
        self.assertTrue(all(r["ok"] for r in rows.values()))
        self.assertEqual({r["fix"] for r in rows.values()}, {""})

    def test_missing_tesseract(self):
        self.patched(tesseract=(None, False))
        code, rows = self.rows()
        self.assertEqual(code, 2)
        for name in ("tesseract", "eng", "osd"):
            self.assertFalse(rows[name]["ok"], name)
            self.assertIn("Tesseract-OCR", rows[name]["fix"])

    def test_missing_eng(self):
        self.patched(langs=("osd",))
        code, rows = self.rows()
        self.assertEqual(code, 2)
        self.assertFalse(rows["eng"]["ok"])
        self.assertIn("eng.traineddata", rows["eng"]["fix"])
        self.assertTrue(rows["osd"]["ok"])

    def test_mal_required_only_in_en_ml_mode(self):
        self.patched(langs=("eng", "osd"))
        code, rows = self.rows(("en",))
        self.assertEqual(code, 0)
        self.assertNotIn("mal", rows)
        code, rows = self.rows(("en", "ml"))
        self.assertEqual(code, 2)
        self.assertFalse(rows["mal"]["ok"])
        self.assertIn("mal.traineddata", rows["mal"]["fix"])

    def test_missing_node(self):
        self.patched(node=False)
        code, rows = self.rows()
        self.assertEqual(code, 2)
        self.assertFalse(rows["node"]["ok"])
        self.assertIn("nodejs.org", rows["node"]["fix"])

    def test_failed_chromium_launch(self):
        def boom():
            raise RuntimeError("Executable doesn't exist")

        self.patched(chromium_check=boom)
        code, rows = self.rows()
        self.assertEqual(code, 2)
        self.assertFalse(rows["chromium"]["ok"])
        self.assertIn("playwright install chromium", rows["chromium"]["fix"])

    def test_missing_font(self):
        def boom():
            raise ValueError("Missing DejaVuSans.ttf in DIGITIZE_FONTS")

        self.patched(fonts_check=boom)
        code, rows = self.rows()
        self.assertEqual(code, 2)
        self.assertIn("DejaVuSans.ttf", rows["fonts"]["detail"])
        self.assertIn("DIGITIZE_FONTS", rows["fonts"]["fix"])

    def test_unwritable_workspace(self):
        self.patched()
        blocker = Path(self.tmp.name) / "file.txt"
        blocker.write_text("x")
        self.work = blocker / "work"
        code, rows = self.rows()
        self.assertEqual(code, 2)
        self.assertFalse(rows["workspace"]["ok"])
        self.assertIn("--work", rows["workspace"]["fix"])

    def test_off_path_tesseract_fails_without_changing_path(self):
        self.patched(tesseract=(TESS, False))
        before = os.environ["PATH"]
        code, rows = self.rows()
        self.assertEqual(code, 2)
        self.assertEqual(os.environ["PATH"], before)
        self.assertFalse(rows["tesseract"]["ok"])
        self.assertIn("not on PATH", rows["tesseract"]["detail"])
        self.assertIn("this session only", rows["tesseract"]["fix"])
        self.assertIn("does not change PATH", rows["tesseract"]["fix"])

    def test_doctor_never_modifies_environment(self):
        self.patched(tesseract=(None, False))
        before = dict(os.environ)
        self.rows(("en", "ml"))
        self.assertEqual(dict(os.environ), before)


class CliExitCodes(DoctorBase):
    def cli(self, *extra):
        out, err = io.StringIO(), io.StringIO()
        argv = ["digitize", "doctor", "--work", str(self.work), *extra]
        with (
            mock.patch.object(sys, "argv", argv),
            contextlib.redirect_stdout(out),
            contextlib.redirect_stderr(err),
        ):
            code = main()
        return code, json.loads(out.getvalue())

    def test_exit_zero_when_all_pass(self):
        self.patched()
        code, payload = self.cli()
        self.assertEqual((code, payload["failed"], payload["exit"]), (0, 0, 0))

    def test_exit_two_with_remediation_on_failure(self):
        self.patched(tesseract=(None, False))
        code, payload = self.cli()
        self.assertEqual(code, 2)
        self.assertGreaterEqual(payload["failed"], 1)
        bad = [c for c in payload["checks"] if not c["ok"]]
        self.assertTrue(bad)
        self.assertTrue(all(c["fix"] for c in bad))


class RealChecks(unittest.TestCase):
    """Unmocked checks that fail by construction."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)

    def test_empty_font_directory_reports_missing_font(self):
        with mock.patch.dict(os.environ, {"DIGITIZE_FONTS": self.tmp.name}):
            with self.assertRaisesRegex(ValueError, "Missing"):
                doctor.fonts_check()
            row = doctor.attempt("fonts", "fix", doctor.fonts_check)
        self.assertFalse(row["ok"])
        self.assertEqual(row["fix"], "fix")

    def test_wrong_font_identity(self):
        source = Path(os.getenv("DIGITIZE_FONTS", ""))
        real = source / "LiberationSerif-Regular.ttf"
        if not real.is_file():
            self.skipTest("DIGITIZE_FONTS not set to the private font directory")
        # DejaVuSans.ttf is the first required font; give it another font's data.
        shutil.copy(real, Path(self.tmp.name) / "DejaVuSans.ttf")
        with (
            mock.patch.dict(os.environ, {"DIGITIZE_FONTS": self.tmp.name}),
            self.assertRaisesRegex(ValueError, "Wrong font"),
        ):
            doctor.fonts_check()

    def test_bogus_chromium_path_still_fails(self):
        if not os.getenv("DIGITIZE_FONTS"):
            self.skipTest("DIGITIZE_FONTS not set; fonts are needed before launch")
        bogus = str(Path(self.tmp.name) / "no-such-chrome.exe")
        env = {"DIGITIZE_CHROMIUM": bogus}
        with mock.patch.dict(os.environ, env):
            row = doctor.attempt("chromium", "fix", doctor.chromium_check)
        self.assertFalse(row["ok"])
        self.assertEqual(row["fix"], "fix")


if __name__ == "__main__":
    unittest.main()
