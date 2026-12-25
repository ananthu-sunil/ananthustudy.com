import { test } from "node:test";
import assert from "node:assert/strict";
import { existsSync } from "node:fs";
import { pages, meta, classes } from "./src/data.ts";
test("Every navigation destination has a page and unique metadata", () => {
  assert.equal(pages.length, 5);
  assert.equal(new Set(pages.map((_, i) => meta(i).title)).size, 5);
  pages.forEach(([path], i) => {
    assert.ok(existsSync("src/app" + path + "/page.tsx"));
    assert.equal(meta(i).openGraph.description, meta(i).description);
  });
});
test("Class links follow Kerala grade order", () =>
  assert.deepEqual(
    classes.map((c) => c[0]),
    ["SSLC", "Plus One", "Plus Two"],
  ));
test("Canonical URLs use the configured origin", async () => {
  process.env.SITE_URL = "https://example.org/";
  const data = await import("./src/data.ts?configured");
  assert.equal(
    data.meta(1).alternates.canonical,
    "https://example.org/question-papers",
  );
});
test("Unconfigured previews omit canonical and Open Graph URLs", async () => {
  delete process.env.SITE_URL;
  const preview = await import("./src/data.ts?preview");
  for (const index of preview.pages.keys()) {
    assert.equal(preview.meta(index).alternates, undefined);
    assert.equal(preview.meta(index).openGraph.url, undefined);
  }
});
test("Each page uses a distinct description and matches its navigation route", async () => {
  process.env.SITE_URL = "https://example.org/";
  const live = await import("./src/data.ts?live");
  assert.equal(
    new Set(pages.map((_, i) => live.meta(i).description)).size,
    pages.length,
  );
  for (const [index, [path]] of pages.entries()) {
    assert.equal(live.meta(index).openGraph.url, "https://example.org" + path);
  }
});

import {
  options,
  grades,
  subjects,
  exams,
  boards,
} from "./src/catalogue/taxonomy.ts";
import {
  parse,
  serialize,
  change,
  discover,
  subjectMatches,
} from "./src/catalogue/filters.ts";
import { resources, resolveDocument } from "./src/catalogue/resources.ts";
import { ResourceCard } from "./src/catalogue/card.ts";
import { renderToStaticMarkup } from "react-dom/server";
import { createElement } from "react";

const sample = {
  id: "a",
  title: "Practice set",
  slug: "practice-set",
  board: "kerala",
  class: "plus-one",
  streams: ["commerce"],
  subject: "computer-application",
  exam: "christmas",
  year: 2025,
  session: "December",
  medium: "english",
  type: "paper",
  status: "pending",
  source: "Test",
  licence: "test only",
  added: "2025-01-01",
  updated: "2025-01-01",
};
const query =
  "class=plus-one&stream=commerce&subject=computer-application&exam=christmas&year=2025";
test("All class links and subject and exam references resolve", () => {
  for (const [name, , id] of classes) {
    assert.ok(boards.kerala.classes.includes(id));
    assert.equal(grades[id].name, name);
    const available = options("kerala", id);
    assert.ok(available.subjects.length);
    for (const key of available.subjects) assert.ok(subjects[key]);
    for (const key of available.exams) assert.ok(exams[key]);
  }
});
test("SSLC has no stream and higher secondary has shared and distinct subjects", () => {
  assert.deepEqual(options("kerala", "sslc").streams, []);
  const science = options("kerala", "plus-one", "science").subjects;
  assert.ok(
    science.includes("english") &&
      science.includes("physics") &&
      !science.includes("accountancy"),
  );
});
test("URLs round-trip and reset without stale defaults", () => {
  assert.equal(serialize(parse(query).filters), query);
  assert.equal(serialize(parse("").filters), "");
  assert.equal(serialize({}), "");
});
test("Malformed, repeated and unsupported selections are safe", () => {
  for (const q of [
    "class=__proto__",
    "class=sslc&class=plus-one",
    "year=2025abc",
    "medium=constructor",
    "exam=%ZZ",
    "board=unknown",
    "class=sslc&stream=science",
  ]) {
    assert.ok(parse(q).invalid, q);
  }
});
test("Changes retain compatible criteria and drop invalid ones", () => {
  const f = parse(query).filters;
  assert.equal(change(f, { stream: "science" }).subject, undefined);
  assert.equal(change(f, { class: "sslc" }).stream, undefined);
  assert.equal(change(f, { class: "sslc" }).year, "2025");
  assert.equal(
    change({ ...f, subject: "english" }, { stream: "science" }).subject,
    "english",
  );
});
test("Tokens search titles, aliases, classes, streams, sessions, examinations and years", () => {
  assert.ok(subjectMatches("mathematics", "MaTHs"));
  assert.deepEqual(
    discover([sample], {
      q: " PRACTICE   CA class 11 commerce Christmas 2025 dec ",
    }),
    [sample],
  );
  assert.deepEqual(discover([sample], { q: "physics" }), []);
});
test("Combined filters narrow search and shared records match streams", () => {
  const f = parse(query + "&medium=english&type=paper&q=ca").filters;
  assert.deepEqual(
    discover([sample, { ...sample, id: "b", medium: "malayalam" }], f),
    [sample],
  );
  assert.equal(
    discover([{ ...sample, subject: "english", streams: [] }], {
      stream: "science",
    }).length,
    1,
  );
});
test("Deterministic newest-first order with unique ids", () => {
  assert.deepEqual(
    discover([sample, sample, { ...sample, id: "b", year: 2026 }], {}).map(
      (x) => x.id,
    ),
    ["b", "a"],
  );
  assert.deepEqual(discover([], {}), []);
  assert.equal(discover(resources, {}).length, resources.length);
});
test("Unavailable cards cannot expose document actions", () => {
  for (const status of ["pending", "unavailable", "available"]) {
    const item = { ...sample, status };
    const html = renderToStaticMarkup(
      createElement(ResourceCard, {
        item,
        records: [item],
        actions: () => "Download",
      }),
    );
    assert.match(html, /Computer Application/);
    assert.doesNotMatch(html, /Download/);
  }
  assert.equal(
    resolveDocument("a", [{ ...sample, documentRef: "private" }]),
    undefined,
  );
});
test("Available card delegates actions by stable ID and resolves the related key", () => {
  const item = {
    ...sample,
    status: "available",
    documentRef: "fixture",
    answerKeyId: "key",
  };
  const html = renderToStaticMarkup(
    createElement(ResourceCard, {
      item,
      records: [item, { ...item, id: "key", type: "answer-key" }],
      actions: (id) => "action-" + id,
    }),
  );
  assert.match(html, /Answer key available/);
  assert.match(html, /action-a/);
});
