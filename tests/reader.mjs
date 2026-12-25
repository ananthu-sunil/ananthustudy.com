import { chromium } from "playwright-core";
import assert from "node:assert/strict";
import { mkdirSync, readFileSync } from "node:fs";
import { createRequire } from "node:module";
const require = createRequire(import.meta.url);
const dir = process.env.SCREENSHOTS || "/tmp/study-checks";
mkdirSync(dir, { recursive: true });
const browser = await chromium.launch({ executablePath: process.env.CHROMIUM });
const root = "http://127.0.0.1:3000/study?id=";
const errors = [];
async function page(mobile = false) {
  const p = await browser.newPage({
    viewport: mobile
      ? { width: 360, height: 800 }
      : { width: 1440, height: 900 },
    isMobile: mobile,
    hasTouch: mobile,
  });
  p.setDefaultTimeout(15000);
  p.on("pageerror", (e) => errors.push(e.message));
  p.on("console", (m) => {
    if (m.type() === "error") errors.push(m.text());
  });
  return p;
}
function ui(p) {
  const click = (name) =>
    p
      .getByRole("button", { name, exact: true })
      .filter({ visible: true })
      .first()
      .click();
  const snap = async (name) => {
    await p.waitForTimeout(230);
    await p.screenshot({ path: dir + "/" + name + ".jpg", quality: 82 });
  };
  const draw = async (x, y, u, v) => {
    const box = await p.locator(".sheet .ink").first().boundingBox();
    const xy = (a, b) => [box.x + box.width * a, box.y + box.height * b];
    await p.mouse.move(...xy(x, y));
    await p.mouse.down();
    await p.mouse.move(...xy(u, v), { steps: 10 });
    await p.mouse.up();
  };
  const download = async (name, file) => {
    const [d] = await Promise.all([p.waitForEvent("download"), click(name)]);
    await d.saveAs(dir + "/" + file);
  };
  const audit = async () => {
    await p.addScriptTag({ path: require.resolve("axe-core/axe.min.js") });
    const issues = await p.evaluate(async () =>
      (await axe.run()).violations.map((v) => [
        v.id,
        v.nodes.slice(0, 3).map((n) => n.target),
      ]),
    );
    console.log("axe", JSON.stringify(issues));
    assert.deepEqual(issues, []);
  };
  return { click, snap, draw, download, audit };
}
try {
  const p = await page();
  const { click, snap, draw, download, audit } = ui(p);
  await p.goto(root + "test-text&from=class%3Dplus-one");
  await p.locator(".textLayer span").first().waitFor();
  await snap("desktop");
  await audit();
  await click("Next page");
  await p.waitForURL("**page=2");
  await click("Previous page");
  await click("Zoom in");
  await click("Zoom out");
  await click("Rotate clockwise");
  await p.waitForSelector('.sheet[data-angle="90"]');
  for (let i = 0; i < 3; i++) await click("Rotate clockwise");
  await click("Pen");
  await draw(0.18, 0.26, 0.6, 0.26);
  await click("Undo");
  await click("Redo");
  await click("Revision");
  await draw(0.21, 0.32, 0.73, 0.49);
  await p.getByLabel("Question label").fill("Q1");
  await p
    .getByLabel("Personal note")
    .fill("Review the angle sum before the next practice session.");
  await click("Save mark");
  await snap("annotation");
  await click("Revision panel");
  await p.getByText("Q1", { exact: true }).waitFor();
  await snap("revision");
  await click("Close panel");
  await click("Bookmark");
  await p.waitForSelector('.save:text("Saved locally")');
  await p.reload();
  await click("Revision panel");
  await p.getByText("Q1", { exact: true }).waitFor();
  await click("Close panel");
  await click("Dark reader");
  await snap("dark");
  await click("Dark reader");
  await click("Focus mode");
  await snap("focus");
  await click("Focus mode");
  await click("Find text");
  await p.getByLabel("Search in document").fill("triangle");
  await click("Find");
  await click("Next match");
  await p.locator(".currentHit").first().waitFor();
  await click("Close panel");
  await click("Downloads and settings");
  await download("Original PDF", "original.pdf");
  assert.deepEqual(
    readFileSync(dir + "/original.pdf"),
    readFileSync("public/papers/test-text.pdf"),
  );
  await download("Back up JSON", "backup.json");
  assert.equal(JSON.parse(readFileSync(dir + "/backup.json")).marks.length, 2);
  await download("Export annotated PDF", "export.pdf");
  p.once("dialog", (d) => d.accept());
  await p.locator("input[type=file]").setInputFiles(dir + "/backup.json");
  await p.getByText("Backup restored").waitFor();
  await click("Dismiss");
  await click("Single page");
  await p.waitForFunction(
    () => document.querySelectorAll(".paperArea .sheet").length === 1,
  );
  await click("Continuous scroll");
  await click("Fit page");
  await click("Fit width");
  await click("Close panel");
  await p.getByLabel("Back to catalogue").click();
  await p.waitForURL("**/question-papers?class=plus-one");
  console.log("desktop passed");
  await p.goto(root + "test-rotated&page=1");
  await p.waitForSelector('.sheet[data-angle="90"] .ink');
  await click("Highlighter");
  await draw(0.2, 0.2, 0.4, 0.2);
  await p.getByLabel("Back to catalogue").click();
  await p.waitForURL("**/question-papers");
  await p.goto(root + "test-rotated&page=1");
  await click("Downloads and settings");
  await download("Back up JSON", "navigation.json");
  assert.equal(
    JSON.parse(readFileSync(dir + "/navigation.json")).marks[0].color,
    "#ffca28",
  );
  await click("Close panel");
  await click("Revision panel");
  await click("All notes & marks");
  await click("Edit mark");
  await click("Delete mark");
  await click("Close panel");
  await click("Rectangle");
  await draw(0.2, 0.2, 0.6, 0.6);
  await click("Downloads and settings");
  await download("Export annotated PDF", "rotation.pdf");
  await p.goto(root + "test-text");
  await click("Read");
  await p.locator(".textLayer span").first().waitFor();
  await p.evaluate(() => {
    const span = [...document.querySelectorAll(".textLayer span")].find((el) =>
      el.textContent.includes("Angles"),
    );
    const range = document.createRange();
    range.selectNodeContents(span);
    const sel = getSelection();
    sel.removeAllRanges();
    sel.addRange(range);
  });
  await click("More tools");
  await click("Use #15803d");
  await click("Highlight text");
  await click("Highlighter");
  await draw(0.2, 0.28, 0.4, 0.28);
  await click("Downloads and settings");
  await download("Back up JSON", "colours.json");
  const marks = JSON.parse(readFileSync(dir + "/colours.json")).marks;
  for (const kind of ["Highlight text", "Highlighter"])
    assert.ok(
      marks.some((m) => m.kind === kind && m.color === "#15803d"),
      kind,
    );
  await click("Close panel");
  await click("Undo");
  await click("Undo");
  await click("Pages and bookmarks");
  await p.getByText("Document outline").click();
  await p.getByText("Study sheet 3").click();
  await p.waitForURL("**page=3");
  await p.goto(root + "test-broken");
  await p.getByText(/could not be opened/).waitFor();
  await snap("error");
  await p.goto(root + "unlisted");
  await p.getByText("Document unavailable").waitFor();
  await snap("unavailable");
  await p.goto(root + "test-scan");
  await click("Find text");
  await p.getByLabel("Search in document").fill("triangle");
  await click("Find");
  await p.getByText(/No searchable text/).waitFor();
  const restricted = await page();
  await restricted.addInitScript(() =>
    Object.defineProperty(window, "indexedDB", {
      get() {
        throw new Error("blocked");
      },
    }),
  );
  await restricted.goto(root + "test-text");
  await restricted.waitForSelector('.save:text("Storage unavailable")');
  await restricted.close();
  const mobile = await page(true);
  const m = ui(mobile);
  await mobile.goto(root + "test-text");
  await mobile.locator(".textLayer span").first().waitFor();
  await m.snap("mobile");
  await m.audit();
  await mobile.getByRole("button", { name: "Pen", exact: true }).tap();
  const client = await mobile.context().newCDPSession(mobile);
  for (const [type, x] of [
    ["touchStart", 70],
    ["touchMove", 185],
    ["touchMove", 215],
    ["touchEnd", 0],
  ]) {
    await client.send("Input.dispatchTouchEvent", {
      type,
      touchPoints: x ? [{ x, y: 240 }] : [],
    });
  }
  await mobile.locator("button[aria-label=Undo]:enabled").waitFor();
  await m.click("More tools");
  await m.click("Ellipse");
  for (const width of [320, 360, 390, 430, 768, 1024, 1440, 800]) {
    await mobile.setViewportSize({ width, height: width === 800 ? 360 : 800 });
    await mobile.waitForTimeout(100);
    assert.ok(
      await mobile.evaluate(
        () =>
          document.documentElement.scrollWidth <= innerWidth &&
          [...document.querySelectorAll(".controls,.tools,.docbar")].every(
            (n) => n.scrollWidth <= n.clientWidth + 1,
          ),
      ),
      String(width),
    );
  }
  console.log("mobile passed");
  await mobile.setViewportSize({ width: 390, height: 844 });
  for (const fixture of ["text", "large"]) {
    await mobile.goto(root + "test-" + fixture);
    await mobile.waitForFunction(() => {
      const c = document.querySelector(".sheet canvas");
      return c && c.getContext("2d").getImageData(10, 10, 1, 1).data[3] === 255;
    });
    const ms = await mobile.evaluate(() => Math.round(performance.now()));
    await m.click("Next page");
    await mobile.waitForTimeout(800);
    console.log(
      fixture,
      ms,
      await mobile.evaluate(() => {
        const c = [...document.querySelectorAll("canvas")];
        return [
          c.length,
          c.reduce((n, node) => n + node.width * node.height * 4, 0),
        ];
      }),
    );
  }
  assert.deepEqual(errors, []);
} finally {
  await browser.close();
}
