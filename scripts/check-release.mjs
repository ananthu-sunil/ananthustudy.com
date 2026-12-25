import { readFileSync, readdirSync, lstatSync } from "node:fs";
import { createHash } from "node:crypto";
import assert from "node:assert/strict";
import {
  boards,
  grades,
  types,
  media,
  options,
} from "../src/catalogue/taxonomy.ts";
const dir = "public/papers/approved/";
const qa =
  process.env.STUDY_QA_BUILD === "1" &&
  process.env.NEXT_PUBLIC_STUDY_TEST === "1" &&
  process.env.STATIC_EXPORT === "1";
assert.ok(
  !lstatSync("public/papers").isSymbolicLink() &&
    !lstatSync(dir.slice(0, -1)).isSymbolicLink() &&
    !lstatSync(dir + "manifest.json").isSymbolicLink(),
);
for (const name of readdirSync("public/papers")) {
  assert.ok(
    name === "approved" ||
      ((qa || process.env.npm_lifecycle_event === "predev") &&
        /^test-[a-z]+\.pdf$/.test(name)),
    "Unexpected document outside the managed release",
  );
}
const entries = JSON.parse(readFileSync(dir + "manifest.json", "utf8"));
const allowed = new Set(
  "id title publisher attribution added updated board class streams subject exam year session medium type slug source sourceUrl licence status documentRef sha256 fileSize pageCount paperId answerKeyId solutionId".split(
    " ",
  ),
);
const ids = new Set(entries.map((r) => r.id));
assert.equal(entries.length, ids.size);
const records = new Map(entries.map((r) => [r.id, r]));
const files = new Set(["manifest.json"]);
for (const r of entries) {
  assert.ok(
    Object.keys(r).every((k) => allowed.has(k)) && r.attribution && r.publisher,
  );
  assert.ok(/^r-[a-f0-9]{24}$/.test(r.id) && r.title && r.session && r.slug);
  assert.ok(
    Object.hasOwn(boards, r.board) && boards[r.board].classes.includes(r.class),
  );
  assert.ok(
    Number.isInteger(r.year) &&
      r.year >= boards[r.board].firstYear &&
      r.year <= new Date().getFullYear(),
  );
  assert.ok(
    Object.hasOwn(types, r.type) &&
      Object.hasOwn(media, r.medium) &&
      grades[r.class].exams.includes(r.exam),
  );
  assert.ok(
    Array.isArray(r.streams) &&
      (r.streams.length
        ? r.streams.every(
            (s) =>
              Object.hasOwn(grades[r.class].groups, s) &&
              options(r.board, r.class, s).subjects.includes(r.subject),
          )
        : grades[r.class].common.includes(r.subject)),
  );
  for (const [field, type] of [
    ["answerKeyId", "answer-key"],
    ["solutionId", "solution"],
  ]) {
    if (r[field]) {
      const child = records.get(r[field]);
      assert.ok(child?.type === type && child.paperId === r.id);
    }
  }
  if (r.paperId) {
    const paper = records.get(r.paperId);
    assert.ok(
      paper &&
        ["paper", "model"].includes(paper.type) &&
        ["answer-key", "solution"].includes(r.type),
    );
    assert.equal(
      paper[r.type === "solution" ? "solutionId" : "answerKeyId"],
      r.id,
    );
    for (const key of [
      "board",
      "class",
      "streams",
      "subject",
      "year",
      "medium",
      "session",
      "exam",
    ])
      assert.deepEqual(r[key], paper[key]);
  }
  if (!qa) assert.ok(!r.title.startsWith("Synthetic QA"));
  if (r.sourceUrl) {
    const u = new URL(r.sourceUrl);
    assert.ok(
      u.protocol === "https:" &&
        !u.username &&
        !u.password &&
        !u.search &&
        !u.hash,
    );
  }
  if (r.status === "external") {
    assert.ok(r.sourceUrl && r.licence === "link-only" && !r.documentRef);
    continue;
  }
  assert.ok(
    r.status === "available" &&
      r.licence === "verified" &&
      /^[a-f0-9]{64}$/.test(r.sha256),
  );
  const file = r.sha256 + ".pdf";
  assert.equal(r.documentRef, "/papers/approved/" + file);
  assert.ok(!files.has(file) && !lstatSync(dir + file).isSymbolicLink());
  const bytes = readFileSync(dir + file);
  assert.equal(createHash("sha256").update(bytes).digest("hex"), r.sha256);
  assert.equal(bytes.length, r.fileSize);
  if (!qa) assert.ok(!bytes.includes("AnanthuSyntheticFixture"));
  files.add(file);
}
assert.deepEqual(new Set(readdirSync(dir)), files);
