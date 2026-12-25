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
