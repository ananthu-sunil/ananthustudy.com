import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import fitz
import numpy as np

from .batch import batch
from .config import DEFAULT, grants, profile
from .engine import process
from .pathsafe import check, read, sha
from .validate import compare, pixels


def fixture(path, mode="banner"):
    with fitz.open() as doc:
        for i in range(2 if mode == "banner" else 1):
            p = doc.new_page(width=400, height=500)
            p.insert_text((45, 205), "Question 1: x + y = 0.02 m/s (3)")
            p.insert_htmlbox(fitz.Rect(30, 235, 370, 285), "മലയാളം 10² − 1 = 99")
            p.draw_rect((30, 300, 140, 350))
            p.draw_line((30, 320), (140, 320))
            p.draw_line((200, 370), (200, 300))
            p.draw_line((200, 370), (320, 370))
            p.draw_line((200, 370), (300, 310))
            if mode == "composite":
                p.insert_text((45, 40), "HSSLiVE.IN")
                refs = p.get_contents()
                doc.update_stream(refs[0], b"\n".join(doc.xref_stream(x) for x in refs))
                p.set_contents(refs[0])
            if mode == "banner":
                p.insert_text((45, 40), "HSSLiVE.IN HSSLIVE.IN")
            if mode == "rotated":
                p.insert_text(
                    (75, 210),
                    "HSSLIVE.IN",
                    morph=(fitz.Point(75, 210), fitz.Matrix(42)),
                    stroke_opacity=0.25,
                    render_mode=1,
                )
                p.set_rotation(90)
            if mode in ("logo", "interior"):
                im = np.zeros((20, 55, 3), dtype=np.uint8)
                im[:, :25, 0] = 255
                im[:, 25:, 2] = 200
                p.insert_image(
                    (40, 30, 95, 50) if mode == "logo" else (40, 170, 95, 190),
                    pixmap=fitz.Pixmap(fitz.csRGB, 55, 20, im.tobytes(), False),
                )
            if mode == "vector":
                p.draw_rect((60, 36, 170, 57), color=(1, 0, 0), stroke_opacity=0.25)
            if mode == "reference":
                p.insert_text((30, 60), "Copyright HSSLIVE.IN. Discuss the website.")
            if mode == "form":
                with fitz.open() as stamp:
                    stamp.new_page(width=150, height=50).draw_circle(
                        (50, 25), 15, color=(0, 1, 0)
                    )
                    p.show_pdf_page(fitz.Rect(20, 20, 170, 70), stamp, 0)
        doc.set_metadata({"title": "<script>alert(1)</script>"})
        doc.save(path)


def scan(path, mark=True, overlap=False):
    im = np.full((500, 400, 3), 255, dtype=np.uint8)
    im[200:250, 100:160] = 0
    if mark:
        im[20:32, 50:90] = [0, 50, 210]
    if overlap:
        im[:90, 60] = 0
    with fitz.open() as pdf:
        p = pdf.new_page(width=400, height=500)
        p.insert_image(
            p.rect, pixmap=fitz.Pixmap(fitz.csRGB, 400, 500, im.tobytes(), False)
        )
        pdf.xref_set_key(p.get_images()[0][0], "ColorSpace", "/DeviceRGB")
        pdf.save(path)


class Tests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name).resolve()
        self.src = self.base / "incoming" / "paper.pdf"
        self.src.parent.mkdir()
        self.out = self.base / "derived.pdf"
        self.work = self.base / "review"

    def authorize(self, p=DEFAULT):
        result = process(self.src, None, self.work, p, {}, "detect")
        report = Path(result["report"])
        self.assertNotIn("<script>", report.read_text("utf8"))
        rows = read(report.with_name("manifest.json"))["regions"]
        proof = self.base / "authorization.json"
        proof.write_text(
            json.dumps(
                [
                    {
                        "sha256": sha(self.src),
                        "ids": [r["id"] for r in rows if r["method"] != "review"],
                        "reviewer": "Test author",
                        "evidence": "Synthetic artwork created in this test",
                        "promotional_only": True,
                    }
                ]
            )
        )
        return grants(proof)

    def ground(self, mode, count=1):
        fixture(self.src, mode)
        before = sha(self.src)
        auth = self.authorize()
        result = process(self.src, self.out, self.work, DEFAULT, auth)
        self.assertEqual(
            count,
            result["processed"],
            read(Path(result["report"]).with_name("manifest.json"))["regions"],
        )
        self.assertTrue(
            process(self.src, self.out, self.work, DEFAULT, auth, "verify")["replayed"]
        )
        self.assertEqual(before, sha(self.src))
        clean = self.base / "truth.pdf"
        fixture(clean, "clean")
        with fitz.open(clean) as d, fitz.open(self.out) as out:
            self.assertEqual(len(out), count)
            for p in out:
                self.assertTrue(np.array_equal(pixels(d[0]), pixels(p)))
                self.assertIn("0.02", p.get_text())
                self.assertTrue(any(0xD00 <= ord(c) <= 0xD7F for c in p.get_text()))

    def test_selective_rebuild(self):
        self.ground("composite")
        regions = read(next(self.work.glob("*/manifest.json")))["regions"]
        self.assertTrue(any(r["method"] == "reconstruct" for r in regions))

    def test_banner(self):
        self.ground("banner", 2)

    def test_logo(self):
        self.ground("logo")

    def test_angled(self):
        self.ground("rotated")

    def test_vector(self):
        self.ground("vector")

    def test_form(self):
        self.ground("form")

    def test_only_scan_guard(self):
        scan(self.src)
        process(self.src, self.out, self.work, DEFAULT, self.authorize())
        self.assertEqual(sha(self.out), sha(self.src))

    def test_flattened_diagonal(self):
        from .detect import diagonal

        im = np.full((500, 400, 3), 255, dtype=np.uint8)
        for x in range(50, 345, 35):
            y = 400 - x
            im[y : y + 20, x : x + 4] = 208
            im[y : y + 4, x : x + 18] = 208
        self.assertIsNotNone(diagonal(im))

    def test_scan(self):
        scan(self.src)
        profile = DEFAULT | {
            "regions": [
                {"page": 1, "sha256": sha(self.src), "rect": [0.1, 0.02, 0.25, 0.09]}
            ]
        }
        result = process(
            self.src, self.out, self.work, profile, self.authorize(profile)
        )
        self.assertEqual(result["processed"], 1)
        truth = self.base / "truth.pdf"
        scan(truth, False)
        with fitz.open(truth) as a, fitz.open(self.out) as b:
            self.assertTrue(np.array_equal(pixels(a[0]), pixels(b[0])))

    def test_overlap_retained(self):
        scan(self.src, overlap=True)
        cfg = DEFAULT | {
            "regions": [
                {"page": 1, "sha256": sha(self.src), "rect": [0.1, 0.02, 0.25, 0.09]}
            ]
        }
        process(self.src, self.out, self.work, cfg, self.authorize(cfg))
        self.assertEqual(sha(self.src), sha(self.out))

    def test_reference(self):
        fixture(self.src, "reference")
        process(self.src, self.out, self.work, DEFAULT, self.authorize())
        self.assertEqual(sha(self.src), sha(self.out))

    def test_untagged_interior(self):
        fixture(self.src, "interior")
        process(self.src, self.out, self.work, DEFAULT, self.authorize())
        self.assertEqual(sha(self.out), sha(self.src))

    def test_stale_authorization(self):
        fixture(self.src)
        auth = self.authorize()
        with self.assertRaisesRegex(ValueError, "Stale"):
            process(self.src, self.out, self.work, DEFAULT | {"threshold": 0.96}, auth)
        self.assertFalse(self.out.exists())

    def test_dry_run(self):
        fixture(self.src)
        r = process(self.src, self.out, self.work, DEFAULT, {}, dry=True)
        self.assertTrue(r["dry_run"])
        self.assertFalse(self.out.exists() or self.work.exists())

    def test_clean(self):
        fixture(self.src, "clean")
        r = process(self.src, self.out, self.work, DEFAULT, {})
        self.assertEqual(r["candidates"], 0)
        self.assertEqual(sha(self.out), sha(self.src))

    def test_missing_auth(self):
        fixture(self.src)
        process(self.src, self.out, self.work, DEFAULT, {})
        self.assertEqual(sha(self.out), sha(self.src))
        self.out.write_bytes(b"changed")
        with self.assertRaises(ValueError):
            process(self.src, self.out, self.work, DEFAULT, {}, "verify")

    def test_wrong_pixels(self):
        fixture(self.src, "clean")
        with fitz.open(self.src) as a, fitz.open(self.src) as b:
            b[0].draw_rect((300, 300, 380, 400))
            with self.assertRaisesRegex(ValueError, "outside"):
                compare(a[0], b[0], [{"rect": [0, 0, 0.1, 0.1]}])

    def test_invalid(self):
        self.src.write_bytes(b"invalid")
        with self.assertRaisesRegex(ValueError, "quarantine"):
            process(self.src, self.out, self.work, DEFAULT, {})
        self.assertFalse(self.out.exists())

    def test_paths(self):
        fixture(self.src)
        for path in (
            self.src,
            self.base / ".." / "file.pdf",
            Path.cwd() / "private.pdf",
        ):
            with self.assertRaises(ValueError):
                process(self.src, path, self.work, DEFAULT, {})
        with (
            patch.object(Path, "is_symlink", return_value=True),
            self.assertRaises(ValueError),
        ):
            check(self.work)
        self.out.write_bytes(b"mine")
        with self.assertRaises(ValueError):
            process(self.src, self.out, self.work, DEFAULT, {})
        self.assertEqual(self.out.read_bytes(), b"mine")

    def test_bad_config(self):
        self.src.write_text('{"threshold":0}')
        with self.assertRaises(ValueError):
            profile(self.src)
        with self.assertRaises(TypeError):
            grants(self.src)

    def test_batch(self):
        fixture(self.src)
        nested = self.src.parent / "term"
        nested.mkdir()
        (nested / "copy.pdf").write_bytes(self.src.read_bytes())
        (nested / "bad.pdf").write_bytes(b"bad")
        output = self.base / "outputs"
        with (
            patch("sanitize_tool.engine.publish", side_effect=OSError("interrupted")),
            self.assertRaises(OSError),
        ):
            process(
                self.src,
                output / (sha(self.src) + ".pdf"),
                self.work,
                DEFAULT | {"workers": 2},
                {},
            )
        for _ in range(2):
            r = batch(
                self.src.parent, output, self.work, DEFAULT | {"workers": 2}, {}, False
            )
            self.assertEqual((r["duplicates"], r["failed"], r["processed"]), (1, 1, 1))
        self.assertTrue(any(x.get("resumed") for x in r["files"]))
