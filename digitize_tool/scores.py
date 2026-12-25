"""Exact score parsing and arithmetic for question papers."""

import re
from fractions import Fraction

HALF = Fraction(1, 2)
_NUM = r"(?:\d+½|\d+(?:\.5)?|½)"
_ONE = re.compile(rf"^{_NUM}$")
_EQ = re.compile(r"^(\d+)\s*[×xX]\s*(\d+)\s*=\s*(\d+)$")


def _norm(s):
    return re.sub(r"\s+", " ", s.replace("\u2212", "-").replace("\u00a0", " ")).strip()


def _number(s):
    if not _ONE.match(s):
        return None
    if s == "½":
        return HALF
    if s.endswith("½"):
        return Fraction(int(s[:-1])) + HALF
    return Fraction(s)


def parse(s):
    """Return a Fraction for a printed score, or None when unsupported."""
    if not isinstance(s, str):
        return None
    s = _norm(s)
    for _ in range(2):
        if len(s) > 1 and s[0] + s[-1] in ("()", "[]"):
            s = s[1:-1].strip()
    if not s:
        return None
    parts = [p.strip() for p in s.split("+")]
    values = [_number(p) for p in parts]
    if any(v is None for v in values):
        return None
    return sum(values, Fraction(0))


def equation(s):
    """Return (times, points, total) for 't × p = c', or None."""
    if not isinstance(s, str):
        return None
    m = _EQ.match(_norm(s))
    return tuple(int(g) for g in m.groups()) if m else None


def check_equation(t, p, total):
    return t * p == total


def section_errors(rule, printed):
    """Compare a section rule with its printed equation; return error strings."""
    errors = []
    try:
        take, points = rule["take"], rule["points"]
    except (KeyError, TypeError):
        return ["section rule incomplete"]
    if printed is None or printed == "":
        return errors
    eq = equation(printed)
    if eq is None:
        return [f"unsupported printed equation: {printed}"]
    t, p, c = eq
    if not check_equation(t, p, c):
        errors.append(f"printed equation is wrong: {t} × {p} != {c}")
    if t != take:
        errors.append(f"printed count {t} differs from take {take}")
    if Fraction(p) != Fraction(points):
        errors.append(f"printed points {p} differ from points {points}")
    return errors


def maximum(sections):
    return sum(
        (Fraction(s["take"]) * Fraction(s["points"]) for s in sections), Fraction(0)
    )
