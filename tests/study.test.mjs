import { test } from "node:test";
import assert from "node:assert/strict";
import {
  project,
  local,
  history,
  replace,
  revisions,
  fresh,
  validate,
  importBackup,
} from "../src/study/model.ts";
import { source, related, pageNumber, back } from "../src/study/source.ts";
import { save, load } from "../src/study/storage.ts";
const record = {
  id: "doc",
  subject: "physics",
  class: "plus-one",
  documentRef: "/papers/lab.pdf",
  status: "available",
  type: "paper",
  year: 2026,
};
const session = fresh("doc:hash");
const m = {
  id: "1",
  document: session.key,
  page: 1,
  points: [
    [0.18, 0.48],
    [0.76, 0.55],
  ],
  color: "#0000ff",
  category: "Completed",
  kind: "Revision",
  angle: 0,
  width: 2,
  note: "Try again",
  label: "Q1",
  created: 1,
  modified: 1,
};
test("Only available catalogue PDFs resolve and links never redirect", () => {
  assert.equal(source("doc", [record]).path, record.documentRef);
  for (const path of [
    "/papers/../x.pdf",
    "/papers/a.pdf?x",
    "https://example.org/doc.pdf",
    "/papers/%2e%2e/a.pdf",
    "javascript:alert(1)",
  ])
    assert.equal(source("doc", [{ ...record, documentRef: path }]), null);
  assert.equal(source("doc", [{ ...record, status: "pending" }]), null);
  assert.equal(source("doc", []), null);
  assert.ok(back("//host").startsWith("/question-papers?"));
});
test("Only linked available resources appear", () => {
  const r = { ...record, answerKeyId: "key", solutionId: "missing" };
  assert.equal(related(r.id, [r, { ...record, id: "key" }]).length, 1);
  assert.equal(related(r.id, [r]).length, 0);
});
test("Invalid pages cannot escape document bounds", () => {
  for (const v of [null, "-1", "1.5", "0", "9999", "NaN", "0x2"])
    assert.equal(pageNumber(v, 4, 3), 3);
  assert.equal(pageNumber("2", 4), 2);
});
for (const angle of [0, 90, 180, 270])
  test("Crop-relative round trip at " + angle + " degrees", () => {
    for (const factor of [0.3, 1, 1.8, 4]) {
      const bounds = {
        left: -175,
        top: 42,
        width: factor * (angle % 180 ? 718 : 536),
        height: factor * (angle % 180 ? 536 : 718),
      };
      for (const p of m.points) {
        const [x, y] = project(p, angle);
        const q = local(
          bounds.left + x * bounds.width,
          bounds.top + y * bounds.height,
          bounds,
          angle,
        );
        assert.ok(Math.hypot(p[0] - q[0], p[1] - q[1]) < 1e-10);
      }
    }
  });
test("Immutable edits, deletion, undo, redo and branching history", () => {
  let h = { past: [], marks: [], future: [] };
  h = history(h, replace([], m.id, m));
  h = history(h, replace(h.marks, m.id, { ...m, label: "Q2" }));
  h = history(h, replace(h.marks, m.id));
  assert.equal(h.marks.length, 0);
  h = history(h, "undo");
  assert.equal(h.marks[0].label, "Q2");
  assert.equal(history(h, "redo").marks.length, 0);
  assert.equal(history(h, "undo").marks[0].label, "Q1");
  assert.equal(history(h, []).future.length, 0);
});
test("Revision filters exclude ordinary ink and preserve order", () => {
  assert.deepEqual(
    revisions(
      [{ ...m, kind: "Pen" }, m, { ...m, category: "Important" }],
      "Completed",
    ),
    [m],
  );
});
test("Backup validation isolates content versions and documents", () => {
  const backup = { ...session, marks: [m], bookmarks: [1] };
  assert.deepEqual(
    validate(JSON.parse(JSON.stringify(backup)), session.key, 1),
    backup,
  );
  for (const key of ["doc:changed", "other:hash"])
    assert.throws(() => validate(backup, key, 1));
  for (const bad of [
    { schema: 2 },
    { marks: [m, m] },
    { marks: [{ ...m, document: "other" }] },
    { bookmarks: [9] },
    { marks: [{ ...m, points: [[3, 1]] }] },
    { marks: [{ ...m, color: "url(x)" }] },
  ])
    assert.throws(() => validate({ ...backup, ...bad }, session.key, 1));
});
test("Restricted storage surfaces errors instead of reporting saved", async () => {
  await assert.rejects(load("doc", 1));
  await assert.rejects(save(session));
});

test("Aggregate limits reject combined strokes, text, bookmarks and unknown fields", () => {
  const read = (patch) =>
    importBackup(JSON.stringify({ ...session, ...patch }), session.key, 2);
  assert.equal(read({ marks: [m] }).marks.length, 1);
  for (const patch of [
    { bookmarks: [1, 1] },
    { marks: [{ ...m, extra: {} }] },
    { extra: [] },
    {
      marks: Array.from({ length: 6 }, (_, i) => ({
        ...m,
        id: String(i),
        points: Array(45000).fill([0, 1]),
      })),
    },
    {
      marks: Array.from({ length: 260 }, (_, i) => ({
        ...m,
        id: String(i),
        note: "a".repeat(4000),
      })),
    },
  ])
    assert.throws(() => read(patch), /complexity/);
});
test("Delayed writes serialize, failed saves do not block newer edits, reload waits for pending writes", async (t) => {
  let value,
    opens = 0;
  const db = {
    transaction() {
      const tx = {
        objectStore: () => ({
          put(v) {
            setTimeout(
              () => {
                if (v.page === 2) {
                  tx.error = Error("quota");
                  tx.onabort();
                } else {
                  value = v;
                  tx.oncomplete();
                }
              },
              v.page === 1 ? 35 : 1,
            );
          },
          get() {
            const r = { result: value };
            queueMicrotask(() => r.onsuccess());
            return r;
          },
        }),
      };
      return tx;
    },
  };
  const old = Object.getOwnPropertyDescriptor(globalThis, "indexedDB");
  Object.defineProperty(globalThis, "indexedDB", {
    configurable: true,
    value: {
      open() {
        const r = { result: db };
        setTimeout(() => r.onsuccess(), opens++ === 0 ? 20 : 0);
        return r;
      },
    },
  });
  t.after(() => {
    if (old) Object.defineProperty(globalThis, "indexedDB", old);
    else delete globalThis.indexedDB;
  });
  const { save, load } = await import("../src/study/storage.ts?delayed");
  const results = Promise.allSettled(
    [1, 2, 3, 4].map((page) => save({ ...session, page })),
  );
  const restored = await load(session.key, 4);
  assert.equal(restored.page, 4);
  assert.equal(opens, 1);
  assert.equal((await results)[1].status, "rejected");
});
