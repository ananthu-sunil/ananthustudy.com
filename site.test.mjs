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
