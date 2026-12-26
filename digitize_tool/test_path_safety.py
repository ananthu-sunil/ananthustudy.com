import os
import subprocess
import tempfile
import unittest
from pathlib import Path

from .__main__ import private, safe_work
from .pathsafe import is_link, reject_links


def junction(link, target):
    subprocess.run(
        ["cmd", "/c", "mklink", "/J", str(link), str(target)],
        check=True,
        capture_output=True,
    )


def symlink(link, target):
    try:
        os.symlink(target, link, target_is_directory=True)
    except OSError as e:
        raise unittest.SkipTest(
            "Creating symlinks needs Developer Mode or elevation: " + str(e)
        ) from e


class PathSafety(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name).resolve()
        self.real = self.base / "real"
        self.real.mkdir()

    def make(self, kind, link):
        if kind == "junction":
            if os.name != "nt":
                raise unittest.SkipTest("Junctions exist only on Windows")
            junction(link, self.real)
        else:
            symlink(link, self.real)
        remove = os.rmdir if os.name == "nt" else os.unlink
        self.addCleanup(lambda: os.path.lexists(link) and remove(link))

    def each(self):
        return ("junction", "symlink")

    def test_plain_directory_accepted(self):
        self.assertFalse(is_link(self.real))
        self.assertEqual(private(self.real), self.real)

    def test_link_itself_refused(self):
        for kind in self.each():
            with self.subTest(kind=kind):
                link = self.base / ("l_" + kind)
                self.make(kind, link)
                self.assertTrue(is_link(link))
                with self.assertRaises(ValueError):
                    private(link)

    def test_path_below_link_refused(self):
        for kind in self.each():
            with self.subTest(kind=kind):
                link = self.base / ("p_" + kind)
                self.make(kind, link)
                with self.assertRaises(ValueError):
                    private(link / "work")

    def test_link_beneath_workspace_refused(self):
        for kind in self.each():
            with self.subTest(kind=kind):
                work = self.base / ("w_" + kind)
                (work / "sub").mkdir(parents=True)
                self.make(kind, work / "sub" / "escape")
                with self.assertRaises(ValueError):
                    safe_work(work)

    def test_clean_workspace_accepted(self):
        work = self.base / "clean"
        (work / "sub").mkdir(parents=True)
        safe_work(work)

    def test_input_junction_refused(self):
        for kind in self.each():
            with self.subTest(kind=kind):
                link = self.base / ("i_" + kind)
                self.make(kind, link)
                with self.assertRaises(ValueError):
                    reject_links(link)

    def test_batch_skips_directory_junction_inside_input(self):
        from .__main__ import run

        for kind in self.each():
            with self.subTest(kind=kind):
                src = self.base / ("src_" + kind)
                src.mkdir()
                outside = self.base / ("out_" + kind)
                outside.mkdir()
                (outside / "a.pdf").write_bytes(b"%PDF-1.4\n")
                link = src / "linked"
                if kind == "junction":
                    if os.name != "nt":
                        self.skipTest("Junctions exist only on Windows")
                    junction(link, outside)
                else:
                    symlink(link, outside)
                remove = os.rmdir if os.name == "nt" else os.unlink
                self.addCleanup(lambda p=link, r=remove: os.path.lexists(p) and r(p))
                args = type(
                    "A",
                    (),
                    {
                        "action": "batch",
                        "work": self.base / ("wk_" + kind),
                        "input": src,
                        "output": None,
                        "inbox": None,
                        "state": None,
                        "dry_run": True,
                        "mb": 24,
                        "pages": 120,
                        "pixels": 2400,
                    },
                )()
                result = run(args)
                # Whether or not rglob lists the linked file, it must never be accepted.
                for entry in result["files"]:
                    self.assertIn("error", entry)
                self.assertNotIn("sha256", [k for e in result["files"] for k in e])


if __name__ == "__main__":
    unittest.main()
