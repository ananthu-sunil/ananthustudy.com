"""Property tests: nested unresolved content is never cleared by a parent."""

import tempfile
import unittest
from pathlib import Path

from hypothesis import given, settings
from hypothesis import strategies as st

from digitize_tool.review import content_digest, load, verify, write
from digitize_tool.sample import sample

CHILD_KEYS = ["parts", "options", "alternatives", "children"]

# A tree shape: each node is (child key, [child shapes]).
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


class NestedUnresolvedProperties(unittest.TestCase):
    # Feature: m41-exam-digitization, Property 11
    # Property 11: Nested unresolved content is never cleared by a parent
    # **Validates: Requirements 8.5, 8.6, 8.8**
    @settings(max_examples=100, deadline=None, derandomize=True)
    @given(shapes, st.data(), st.sampled_from(["unresolved", "stale"]))
    def test_single_bad_node_is_reported(self, shape, data, mode):
        with tempfile.TemporaryDirectory() as tmp:
            w = Path(tmp)
            pdf = w / "draft.pdf"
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
            target = data.draw(st.sampled_from(list(all_paths(q))), label="target")
            node = node_at(q, target)
            if mode == "unresolved":
                node["unresolved"] = True
            # Every node, including the root, carries a current confirmation.
            confirm_all(q, w)
            for b in d["blocks"]:
                if b is not q:
                    b["checked"] = content_digest(b, w)
            if mode == "stale":
                node["text"] += " edited"
            write(w, "document", d)
            report = verify(w, pdf)
            reported = [r["path"] for r in load(w, "review") if r.get("index") == 1]
            self.assertIn(target, reported)
            self.assertFalse(report["ready_for_review"])
            self.assertGreater(report["critical"], 0)
            if mode == "unresolved":
                # Ancestors were confirmed against current content and stay clear.
                self.assertEqual(reported, [target])


if __name__ == "__main__":
    unittest.main()
