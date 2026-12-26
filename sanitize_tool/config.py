import re

from .pathsafe import read

DEFAULT = {
    "version": 1,
    "terms": ["HSSLIVE.IN", "HSSLIVE"],
    "methods": ["native", "reconstruct", "raster"],
    "threshold": 0.85,
    "ocr": False,
    "workers": 1,
    "regions": [],
}
# Review and academic overlap protection are mandatory.


def profile(path):
    p = read(path) if path else {}
    if not isinstance(p, dict) or p.keys() - DEFAULT.keys():
        raise ValueError("Unknown profile field")
    p = DEFAULT | p
    if (
        p["version"] != 1
        or not isinstance(p["workers"], int)
        or isinstance(p["workers"], bool)
        or not 1 <= p["workers"] <= 4
        or not isinstance(p["ocr"], bool)
        or not 0.75 <= p["threshold"] <= 1
    ):
        raise ValueError("Invalid profile settings")
    for name in ["terms", "methods", "regions"]:
        if not isinstance(p[name], list) or len(p[name]) > 64:
            raise ValueError("Invalid profile list")
    if (
        set(p["methods"]) - set(DEFAULT["methods"])
        or not p["terms"]
        or any(
            not isinstance(t, str) or not 4 <= len(t.strip()) <= 64 for t in p["terms"]
        )
    ):
        raise ValueError("Invalid method or term")
    for r in p["regions"]:
        x, y, u, v = r["rect"]
        if (
            not 0 <= x < u <= 1
            or not 0 <= y < v <= 1
            or not 1 <= r["page"] <= 120
            or len(r["sha256"]) != 64
        ):
            raise ValueError("Invalid normalized source region")
    return p


def grants(path):
    if not path:
        return {}
    rows = read(path)
    if not isinstance(rows, list):
        raise TypeError("Expected authorization array")
    result = {}
    for row in rows:
        if (
            set(row)
            - {
                "sha256",
                "ids",
                "evidence",
                "reviewer",
                "attribution",
                "url",
                "promotional_only",
            }
            or row.get("promotional_only") is not True
            or not re.fullmatch("[0-9a-f]{64}", str(row.get("sha256", "")))
            or not all(
                isinstance(row.get(k), str) and row[k].strip()
                for k in ("evidence", "reviewer", "sha256")
            )
            or not isinstance(row["ids"], list)
            or not all(
                isinstance(i, str) and re.fullmatch("[0-9a-f]{24}", i)
                for i in row["ids"]
            )
            or row["sha256"] in result
        ):
            raise ValueError("Provide one specific reviewed authorization per SHA-256")
        result[row["sha256"]] = row
    return result
