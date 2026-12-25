import { readdirSync, readFileSync, existsSync } from "node:fs";
import assert from "node:assert/strict";
assert.ok(existsSync("out/study.html"));
for (const path of readdirSync("out", { recursive: true })) {
  assert.doesNotMatch(path, /papers[/\\]test-.*\.pdf$/i);
  if (/\.(html|js|txt|json)$/.test(path))
    assert.doesNotMatch(
      readFileSync("out/" + path, "utf8"),
      /Synthetic QA|AnanthuSyntheticFixture|Geometry · Study lab|test-\(text\|scan\|large|test-(rotated|broken|scan|large)\.pdf/,
      path,
    );
}
console.log("Production export contains no synthetic routes or files");
