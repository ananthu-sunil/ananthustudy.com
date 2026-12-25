"""Property tests: a confirmation is bound to the exact content it covered."""

import copy
import tempfile
import unittest
from pathlib import Path

from hypothesis import given, settings
from hypothesis import strategies as st

from digitize_tool.review import apply_corrections, content_digest, load, verify, write
from digitize_tool.sample import sample

CHILD_KEYS = ["parts", "options", "alternatives", "children"]
# Content and evidence fields; an edit to any of them must void a confirmation.
EDITS = {
    "text": "edited text",
    "candidate": "edited candidate",
    "math_evidence": "edited evidence",
    "score": "(9)",
    "table": [["edited"]],
    "page": 99,
    "bbox": [0.1, 0.1, 0.2, 0.2],
    "label": "edited label",
}

shapes = st.recursive(
    st.just([]),
    lambda kids: st.lists(st.tuples(st.sampled_from(CHILD_KEYS), kids), max_size=3),
    max_leaves=8,
)


def build(children, label="n"):
    node = {"text": label}
    groups = {}
    for i, (key, sub) in enumerate(children):
        groups.setdefault(key, []).append(build(sub, f"{label}{i}"))
    node.update(groups)
    return node


def confirm_all(node, w):
    for key in CHILD_KEYS:
        for child in node.get(key, []):
            confirm_all(child, w)
    node["checked"] = content_digest(node, w)


def node_at(root, path):
    n = root
    for step in path:
        n = n[step]
    return n


def all_paths(node, path=()):
    yield list(path)
    for key in CHILD_KEYS:
        for i, child in enumerate(node.get(key, [])):
            yield from all_paths(child, path + (key, i))


def make_doc(shape):
    d = sample(("en",))
    d["languages"] = ["en"]
    d["instructions"] = {"en": d["instructions"]["en"]}
    q = d["blocks"][1]
    q.pop("math")
    tree = build(shape, "Q")
    q["text"] = tree["text"]
    for key in CHILD_KEYS:
        if key in tree:
            q[key] = tree[key]
    return d, q


class ConfirmationProperties(unittest.TestCase):
    # Feature: m41-exam-digitization, Property 12
    # Property 12: Confirmation is bound to content
    # **Validates: Requirements 6.1, 6.2, 6.3**
    @settings(max_examples=100, deadline=None, derandomize=True)
    @given(shapes, st.data(), st.sampled_from(sorted(EDITS)))
    def test_confirmation_matches_only_exact_content(self, shape, data, field):
        with tempfile.TemporaryDirectory() as tmp:
            w = Path(tmp)
            d, q = make_doc(shape)
            target = data.draw(st.sampled_from(list(all_paths(q))), label="target")
            for b in d["blocks"]:
                confirm_all(b, w)
            write(w, "document", d)
            # Control: everything confirmed on current content, nothing to review.
            verify(w, w / "draft.pdf")
            self.assertEqual([r for r in load(w, "review") if r["index"] == 1], [])

            # apply_corrections confirms the node's exact digest.
            node = node_at(q, target)
            before = content_digest(node, w)
            change = {
                "index": 1,
                "path": target,
                "id": d["source"].get("checksum", "synthetic"),
                "value": copy.deepcopy(node),
                "digest": before,
                "confirm": True,
            }
            self.assertEqual(apply_corrections(d, [change], w), 1)
            self.assertEqual(node["checked"], content_digest(node, w))
            # The confirmation itself never alters the digest.
            self.assertEqual(content_digest(node, w), before)

            # Any content or evidence edit makes the confirmation stale.
            old_ancestors = [
                (p, content_digest(node_at(q, p), w), node_at(q, p).get("checked"))
                for p in all_paths(q)
                if target[: len(p)] == p
            ]
            stale_change = {**change, "value": copy.deepcopy(node)}
            node[field] = copy.deepcopy(EDITS[field])
            self.assertNotEqual(node["checked"], content_digest(node, w))
            for p, old_digest, old_checked in old_ancestors:
                n = node_at(q, p)
                self.assertNotEqual(content_digest(n, w), old_digest)
                self.assertNotEqual(n.get("checked"), content_digest(n, w))
            # A correction carrying the pre-edit digest is refused as stale.
            with self.assertRaises(ValueError):
                apply_corrections(d, [stale_change], w)

            # The verifier reopens the edited node as a P0 item.
            write(w, "document", d)
            report = verify(w, w / "draft.pdf")
            items = [r for r in load(w, "review") if r["index"] == 1]
            self.assertIn(target, [r["path"] for r in items])
            self.assertTrue(all(r["priority"] == "P0" for r in items))
            self.assertFalse(report["ready_for_review"])

    # Feature: m41-exam-digitization, Property 12
    # **Validates: Requirements 6.1, 6.2, 6.3**
    @settings(max_examples=100, deadline=None, derandomize=True)
    @given(st.binary(min_size=1, max_size=64), st.binary(min_size=1, max_size=64))
    def test_source_evidence_bytes_bind_confirmation(self, one, two):
        with tempfile.TemporaryDirectory() as tmp:
            w = Path(tmp)
            (w / "assets").mkdir()
            path = w / "assets" / "crop1.png"
            path.write_bytes(one)
            node = {"text": "x", "crop": "assets/crop1.png"}
            node["checked"] = content_digest(node, w)
            self.assertEqual(node["checked"], content_digest(node, w))
            path.write_bytes(two)
            if one == two:
                self.assertEqual(node["checked"], content_digest(node, w))
            else:
                self.assertNotEqual(node["checked"], content_digest(node, w))


if __name__ == "__main__":
    unittest.main()
