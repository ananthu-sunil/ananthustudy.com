"""Private acceptance metrics for an automatic extraction.

Expected counts come from the operator and appear only in the report. They are
never read by extraction or verification. Reports and workspaces stay in a
private directory outside the checkout.
"""

import shutil
import tempfile
from datetime import UTC, datetime
from fractions import Fraction
from pathlib import Path

from . import scores
from .config import migrate
from .extract import digest
from .review import load, verify, walk, write


def _sections(doc):
    good = []
    for s in doc.get("sections", []):
        try:
            if all(
                isinstance(s[k], int | float)
                for k in ("first", "last", "take", "points")
            ):
                good.append(s)
        except (KeyError, TypeError):
            continue
    return good


def _shown(value):
    return int(value) if value.denominator == 1 else float(value)


def metrics(doc, review):
    """Measure one document and its review items; no expectations involved."""
    active = doc.get("question_languages", ["en"])
    numbers = [
        b["number"]
        for b in doc["blocks"]
        if b.get("kind") == "question"
        and b.get("lang") in active
        and b.get("number") is not None
    ]
    sections = _sections(doc)
    wanted = {n for s in sections for n in range(int(s["first"]), int(s["last"]) + 1)}
    seen = set(numbers)
    equations = [
        n for b in doc["blocks"] for n in walk(b) if n.get("kind") == "equation"
    ]
    figures = [f for p in doc.get("pages", []) for f in p.get("figures", [])]
    priorities = {"P0": 0, "P1": 0, "P2": 0}
    for r in review:
        priorities[r["priority"]] = priorities.get(r["priority"], 0) + 1
    return {
        "questions_detected": len(seen),
        "missing_question_numbers": sorted(wanted - seen),
        "duplicate_question_numbers": sorted(n for n in seen if numbers.count(n) > 1),
        "computed_maximum": _shown(scores.maximum(sections)),
        "equations": len(equations),
        "uncertain_equations": sum(
            bool(e.get("unresolved") or e.get("asset")) for e in equations
        ),
        "figures": len(figures),
        "unassigned_figures": sum(f.get("question") is None for f in figures),
        "review_items": priorities,
    }


def _review_for(w, name):
    """Run verification on a private copy of the workspace with ``name`` as the document."""
    with tempfile.TemporaryDirectory(dir=w) as stage:
        copy = Path(stage) / "w"
        shutil.copytree(
            w,
            copy,
            ignore=shutil.ignore_patterns(
                "*.pdf", "benchmark.json", "review.html", Path(stage).name
            ),
        )
        if name != "document":
            shutil.copyfile(copy / (name + ".json"), copy / "document.json")
        verify(copy, copy / "none.pdf")
        return load(copy, "review")


def benchmark(w, expected_questions=None, expected_maximum=None, sources=()):
    """Write ``benchmark.json`` with automatic and assisted results."""
    w = Path(w)
    before = {str(Path(s).name): digest(Path(s)) for s in sources}
    automatic_doc = migrate(load_raw(w, "extraction"))
    assisted_doc = load(w, "document")
    result = {
        "time": datetime.now(UTC).isoformat(),
        "automatic": metrics(automatic_doc, _review_for(w, "extraction")),
        "assisted": metrics(assisted_doc, _review_for(w, "document")),
        "expected": {
            "questions": expected_questions,
            "maximum": None
            if expected_maximum is None
            else _shown(Fraction(str(expected_maximum))),
        },
    }
    for mode in ("automatic", "assisted"):
        m = result[mode]
        if expected_questions is not None:
            m["questions_match_expected"] = (
                m["questions_detected"] == expected_questions
            )
        if expected_maximum is not None:
            m["maximum_matches_expected"] = Fraction(
                str(m["computed_maximum"])
            ) == Fraction(str(expected_maximum))
    after = {str(Path(s).name): digest(Path(s)) for s in sources}
    result["sources"] = {
        "before": before,
        "after": after,
        "unchanged": before == after,
    }
    write(w, "benchmark", result)
    return result


def load_raw(w, name):
    import json

    return json.loads((Path(w) / (name + ".json")).read_text("utf8"))
