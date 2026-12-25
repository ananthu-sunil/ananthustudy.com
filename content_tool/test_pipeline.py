import csv
import json
import os
import tempfile
import unittest
from datetime import date
from pathlib import Path
from unittest.mock import patch

from openpyxl import load_workbook
from pypdf import PdfWriter
from reportlab.pdfgen.canvas import Canvas

from .__main__ import classify, scan
from .inspection import inspect
from .inventory import encode, export, read
from .metadata import normalize, parse, validate
from .publication import Local, eligible, manifest, publish, safe, seal


def make(path, text="Practice"):
    c = Canvas(str(path), invariant=1)
    c.drawString(50, 400, text)
    c.save()


def approve(row, **kwargs):
    row.update(
        title="Practice",
        publisher="Test lab",
        attribution="Original QA",
        rights="verified",
        verification="verified",
        evidence="PRIVATE",
        notes="private decision",
        status="approved",
    )
    row.update(kwargs)
    row["seal"] = seal(row)
    return row


class Pipeline(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.base = Path(t.name).resolve()
        self.root = self.base / "inputs"
        self.root.mkdir()
        self.path = (
            self.root
            / "Kerala__Plus One__Science__Physics__annual__2024__march__english__paper.pdf"
        )
        make(self.path)
        self.rows = {}
        self.scan()
        self.r = next(iter(self.rows.values()))

    def scan(self):
        scan(self.root, self.rows, (24, 120, 30000))
        classify(list(self.rows.values()))

    def test_name(self):
        self.assertEqual(self.r["class"], "plus-one")
        self.assertEqual(parse("physics2024.pdf"), {})
        self.assertEqual(
            normalize({"subject": "Computer Application"})["subject"],
            "computer-application",
        )

    def test_taxonomy(self):
        for changes in [
            {"class": "sslc"},
            {"streams": "commerce"},
            {"year": str(date.today().year + 1)},
            {"source_url": "https://user:pass@host.org"},
        ]:
            with self.assertRaises(ValueError):
                validate(approve(self.r.copy(), **changes))

    def test_damage(self):
        self.path.write_bytes(b"bad" * 200)
        self.scan()
        self.assertEqual(self.r["id"], next(iter(self.rows)))
        self.assertEqual(self.rows[self.r["id"]]["status"], "quarantined")

    def test_protected(self):
        writer = PdfWriter()
        writer.add_blank_page(500, 500)
        writer.encrypt("test")
        writer.write(self.path)
        self.assertEqual(inspect(self.path)["reason"], "encrypted")

    def test_incremental(self):
        data = encode(self.rows)
        with patch("content_tool.__main__.inspect", side_effect=AssertionError):
            self.scan()
        self.assertEqual(encode(self.rows), data)
        approve(self.r)
        make(self.path, "New version")
        self.scan()
        self.assertNotIn("seal", self.rows[self.r["id"]])

    def test_duplicates(self):
        (self.root / "copy.pdf").write_bytes(self.path.read_bytes())
        self.scan()
        self.assertEqual(self.r["duplicate"], "exact")
        other = next(x for x in self.rows.values() if x != self.r)
        other.update(self.r, id=other["id"], checksum="f" * 64)
        classify([self.r, other])
        self.assertEqual(self.r["duplicate"], "conflict")
        other["session"] = "june"
        classify([self.r, other])
        self.assertFalse(self.r["duplicate"])

    def test_gate(self):
        self.assertEqual(manifest([self.r]), [])
        for field, value in [
            ("rights", "pending"),
            ("verification", "pending"),
            ("evidence", ""),
        ]:
            with self.assertRaises(ValueError):
                eligible(approve(self.r.copy(), **{field: value}))
        approve(self.r)
        self.r["title"] = "Edited"
        with self.assertRaises(ValueError):
            manifest([self.r])

    def test_links(self):
        child = approve(
            self.r.copy(),
            id="r-" + "a" * 24,
            checksum="f" * 64,
            type="solution",
            paper_id=self.r["id"],
        )
        with self.assertRaises(ValueError):
            manifest([child])
        items = manifest([child, approve(self.r)])
        self.assertTrue(any(i.get("solutionId") == child["id"] for i in items))
        self.assertFalse(any(i.get("answerKeyId") for i in items))

    def test_projection(self):
        original = self.path.read_bytes()
        public = publish(self.base, [approve(self.r)], self.root)
        for word in ["PRIVATE", "private decision", "filename", "evidence", "notes"]:
            self.assertNotIn(word, json.dumps(public))
        self.assertEqual(public, publish(self.base, [self.r], self.root))
        self.assertEqual(original, self.path.read_bytes())
        self.assertEqual(
            (self.base / "public" / public[0]["documentRef"][1:]).read_bytes(), original
        )

    def test_external(self):
        item = manifest(
            [approve(self.r, rights="link-only", source_url="https://example.org/p")]
        )[0]
        self.assertNotIn("documentRef", item)

    def test_traversal(self):
        outside = self.base / "a.pdf"
        make(outside)
        with self.assertRaises(ValueError):
            safe(self.root, "../a.pdf")
        with self.assertRaises(ValueError):
            Local(self.base).put(self.path, "../x")

    def test_fixture(self):
        self.path.write_bytes(b"AnanthuSyntheticFixture")
        with patch.dict(os.environ, STUDY_QA_BUILD="0"), self.assertRaises(ValueError):
            Local(self.base).put(self.path, "0" * 64)

    def test_inventory(self):
        export(self.base, [self.r])
        file = self.base / "inventory.xlsx"
        book = load_workbook(file)
        sheet = book.active
        sheet.cell(
            2,
            next(cell.column for cell in sheet[1] if cell.value == "title"),
            "Reviewed",
        )
        book.save(file)
        self.assertEqual(next(iter(read(file, self.rows)))[1]["title"], "Reviewed")
        csvfile = self.base / "inventory.csv"
        with csvfile.open(encoding="utf-8-sig") as f:
            data = list(csv.reader(f))
        data[1][0] = "bad"
        with csvfile.open("w", newline="") as f:
            csv.writer(f).writerows(data)
        with self.assertRaises(ValueError):
            list(read(csvfile, self.rows))

    def test_wrong_workspace(self):
        publish(self.base, [approve(self.r)], self.root)
        with self.assertRaises(ValueError):
            publish(self.base, [], self.root)
        self.assertTrue(list((self.base / "public/papers/approved").glob("*.pdf")))

    def test_explicit_rights(self):
        for patch_values in [{"decision": "review"}, {"rights": "verified?"}]:
            with self.assertRaises(ValueError):
                eligible(
                    approve(
                        self.r.copy(),
                        **normalize({**approve(self.r.copy()), **patch_values}),
                    )
                )

    def test_dry_run(self):
        from argparse import Namespace

        from .__main__ import run

        work = self.base / "work"
        args = Namespace(
            input=self.root,
            output=self.base / "output",
            work=work,
            action="publish",
            mb=24,
            pages=120,
            objects=30000,
            dry_run=True,
        )
        with patch("builtins.print"):
            report = run(args)
        self.assertTrue(report["dry_run"])
        self.assertFalse(work.exists())
        self.assertFalse(args.output.exists())
