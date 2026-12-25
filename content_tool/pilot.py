"""Isolated CI demonstration. Refuses a populated catalogue."""

import csv
import json
import os
import tempfile
from argparse import Namespace
from pathlib import Path

from reportlab.pdfgen.canvas import Canvas

from .__main__ import run
from .metadata import ROOT


def pilot():
    release = ROOT / "public/papers/approved"
    if (
        os.getenv("STUDY_QA_BUILD") != "1"
        or json.loads((release / "manifest.json").read_text())
        or list(release.glob("*.pdf"))
    ):
        raise ValueError("Use a clean QA checkout with an empty catalogue")
    with tempfile.TemporaryDirectory() as temp:
        inbox = Path(temp) / "inbox"
        work = Path(temp) / "private"
        inbox.mkdir()
        file = (
            inbox
            / "kerala__plus-one__science__physics__model__2025__march__english__paper.pdf"
        )
        pdf = Canvas(str(file), pagesize=(600, 800), invariant=True)
        pdf.setSubject("AnanthuSyntheticFixture")
        pdf.setTitle("Synthetic physics practice")
        pdf.setFillColorRGB(0.22, 0.23, 0.8)
        pdf.setFont("Helvetica-Bold", 12)
        pdf.drawString(
            48, 735, "ANANTHU STUDY     /     SYNTHETIC QA     /     NOT AN EXAM PAPER"
        )
        pdf.setFillColorRGB(0.08, 0.1, 0.22)
        pdf.setFont("Helvetica-Bold", 29)
        pdf.drawString(48, 675, "Physics   /   Motion in a line")
        pdf.setFont("Helvetica", 15)
        pdf.drawString(
            48, 627, "A cyclist travels 120 m in 20 seconds at constant speed."
        )
        pdf.setFillColorRGB(0.94, 0.95, 1)
        pdf.roundRect(48, 398, 500, 195, 12, fill=1, stroke=0)
        pdf.setStrokeColorRGB(0.22, 0.23, 0.8)
        pdf.setLineWidth(2)
        pdf.lines([(120, 560, 120, 440), (120, 440, 485, 440), (120, 440, 455, 555)])
        pdf.setFillColorRGB(0.08, 0.1, 0.22)
        pdf.drawString(130, 550, "Distance (m)")
        pdf.drawString(408, 415, "Time (s)")
        pdf.drawString(
            48, 350, "1. Calculate the speed of the cyclist in metres per second."
        )
        pdf.drawString(48, 285, "2. What does the slope of the graph represent?")
        pdf.save()
        args = Namespace(
            input=inbox,
            work=work,
            output=ROOT,
            action="scan",
            mb=24,
            pages=120,
            objects=30000,
            dry_run=False,
        )
        run(args)
        args.inventory = work / "inventory.csv"
        with args.inventory.open(encoding="utf-8-sig") as f:
            row = next(csv.DictReader(f))
        row.update(
            title="Synthetic QA · Physics practice",
            publisher="Ananthu Study",
            attribution="Original practice fixture · For testing only",
            verification="verified",
            rights="verified",
            evidence="Original generated test fixture in pilot.py",
        )
        with args.inventory.open("w", newline="", encoding="utf8") as f:
            writer = csv.DictWriter(f, fieldnames=row)
            writer.writeheader()
            writer.writerow(row)
        args.ids = [row["id"]]
        for action in ["normalize", "approve", "publish"]:
            args.action = action
            run(args)


if __name__ == "__main__":
    pilot()
