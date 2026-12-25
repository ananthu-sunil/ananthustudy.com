import { createRequire } from "node:module";
import { mkdirSync } from "node:fs";
import assert from "node:assert/strict";
const require = createRequire(import.meta.url);
const { chromium } = require("playwright-core");
const dir = process.env.SCREENSHOTS;
if (dir) mkdirSync(dir, { recursive: true });
(async () => {
  const b = await chromium.launch({ executablePath: process.env.CHROMIUM });
  try {
    const p = await b.newPage();
    p.setDefaultTimeout(15000);
    const base = "http://127.0.0.1:3000";
    p.on("pageerror", (e) => {
      throw e;
    });
    const click = (s) => p.locator(s).first().click();
    const shot = async (w, state) => {
      await p.evaluate(() => document.fonts.ready);
      assert.equal(
        await p.evaluate(() => document.documentElement.scrollWidth),
        w,
      );
      if (dir)
        await p.screenshot({
          path: dir + "/" + w + state + ".jpg",
          fullPage: true,
          quality: 83,
        });
      if ([360, 1440].includes(w)) {
        if (!(await p.evaluate(() => !!window.axe)))
          await p.addScriptTag({
            path: require.resolve("axe-core/axe.min.js"),
          });
        assert.deepEqual(
          await p.evaluate(async () =>
            (await axe.run()).violations.map((x) => [
              x.id,
              x.nodes.map((n) => n.target),
            ]),
          ),
          [],
          w + " " + state,
        );
      }
    };
    for (const w of [1440, 360, 320, 390, 768, 1024]) {
      await p.setViewportSize({ width: w, height: 850 });
      for (const route of ["/about", "/contact", "/resources", "/"]) {
        assert.equal((await p.goto(base + route)).status(), 200);
        assert.equal(
          await p.evaluate(() => document.documentElement.scrollWidth),
          w,
        );
      }
      await click('a.card[href$="plus-one"]');
      await p.waitForSelector(".choices");
      await click(".choices button:nth-child(2)");
      await shot(w, "commerce");
      const input = p.locator("input[type=search]");
      await input.pressSequentially("CA");
      await p.waitForSelector(".subjects button");
      assert.equal(await p.locator(".subjects button").count(), 1);
      await click(".subjects button");
      if (w < 880) await click(".filterToggle");
      await p.locator("select").nth(1).selectOption("christmas");
      await p.locator("select").nth(2).selectOption("2025");
      assert.equal(
        p.url(),
        base +
          "/question-papers?class=plus-one&stream=commerce&subject=computer-application&exam=christmas&year=2025",
      );
      await shot(w, "selected");
      await p.locator("select").nth(3).selectOption("malayalam");
      await p.locator("select").nth(4).selectOption("answer-key");
      assert.ok(p.url().includes("medium=malayalam&type=answer-key"));
      await p.goBack();
      await p.waitForURL("**medium=malayalam");
      await p.goBack();
      await p.waitForURL("**year=2025");
      await p.goBack();
      await p.waitForURL("**exam=christmas");
      await p.goForward();
      await p.waitForURL("**year=2025");
      await p.reload();
      await p.waitForSelector(".chips");
      assert.equal(await p.locator("select").nth(2).inputValue(), "2025");
      await click(".choices button:first-child");
      assert.ok(!p.url().includes("subject"));
      await click(".chips button:last-child");
      assert.equal(p.url(), base + "/question-papers");
      await click(".picks button:first-child");
      assert.equal(await p.locator(".choices").count(), 0);
      await input.fill("zzzz");
      await p.getByText("No search results").waitFor();
      await p.goto(base + "/question-papers?class=sslc&stream=science");
      await p.locator("p[role=alert]").waitFor();
      console.log("passed", w);
    }
  } finally {
    await b.close();
  }
})();
