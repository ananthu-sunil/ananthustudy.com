import csv
import json
import os
import tempfile
from zipfile import ZipFile

from openpyxl import Workbook, load_workbook
from openpyxl.styles import Font
from openpyxl.xml import DEFUSEDXML

from .metadata import EDIT, FIELDS, normalize, validate


def atomic(path, data):
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as f:
        f.write(data)
    os.replace(f.name, path)


def encode(value):
    return (
        json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
        + "\n"
    ).encode()


def cell(v):
    s = str(v)
    return "'" + s if s.lstrip().startswith(("=", "+", "-", "@", "'")) else s


def export(folder, rows):
    wb = Workbook()
    sheet = wb.active
    sheet.title = "Inventory"
    sheet.freeze_panes = "D2"
    with (folder / "inventory.csv").open("w", encoding="utf-8-sig", newline="") as out:
        writer = csv.writer(out)
        writer.writerow(FIELDS)
        sheet.append(FIELDS)
        for r in rows:
            data = [cell(r[k]) for k in FIELDS]
            writer.writerow(data)
            sheet.append(data)
    sheet.auto_filter.ref = sheet.dimensions
    for col in sheet[1]:
        col.font = Font(bold=True, color="1438A0" if col.value in EDIT else "48536A")
        sheet.column_dimensions[col.column_letter].width = 25
    wb.save(folder / "inventory.xlsx")


def read(path, records):
    if path.stat().st_size > 32000000:
        raise ValueError("inventory too large")
    if path.suffix.lower() == ".xlsx":
        with ZipFile(path) as z:
            if not DEFUSEDXML or sum(x.file_size for x in z.infolist()) > 100000000:
                raise ValueError("unsafe workbook")
        wb = load_workbook(path, read_only=True, keep_links=False)
        if (
            len(wb.worksheets) != 1
            or (wb.active.max_column or 0) > len(FIELDS)
            or (wb.active.max_row or 0) > 50001
        ):
            raise ValueError("unexpected workbook dimensions")
        data = list(wb.active.values)
        wb.close()
    elif path.suffix.lower() == ".csv":
        with path.open(encoding="utf-8-sig", newline="") as f:
            data = list(csv.reader(f))
    else:
        raise ValueError("use CSV or XLSX")
    if not data or list(data[0]) != FIELDS:
        raise ValueError("inventory headers changed")
    seen = set()
    for line, values in enumerate(data[1:], 2):
        if len(values) != len(FIELDS):
            raise ValueError(f"column count at {line}")
        row = {k: "" if v is None else str(v) for k, v in zip(FIELDS, values)}
        key = row["id"]
        if key not in records or key in seen:
            raise ValueError(f"unknown or repeated ID row {line}")
        seen.add(key)
        old = records[key]
        if any(row[k] != cell(old[k]) for k in FIELDS if k not in EDIT):
            raise ValueError(f"stale or modified generated field row {line}")
        if all(row[k] == cell(old[k]) for k in EDIT):
            continue
        if any(row[k].startswith("=") for k in EDIT):
            raise ValueError("formula rejected")
        patch = normalize({k: row[k].removeprefix("'") for k in EDIT})
        validate(patch, False)
        yield key, patch
