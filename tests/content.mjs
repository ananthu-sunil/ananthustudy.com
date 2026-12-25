import { chromium } from "playwright-core";
import { mkdirSync } from "node:fs";
import assert from "node:assert/strict";
const dir = process.env.SCREENSHOTS || "/tmp/physics-qa";
mkdirSync(dir, { recursive: true });
const browser = await chromium.launch({ executablePath: process.env.CHROMIUM });
try {
  const p = await browser.newPage({ viewport: { width: 1360, height: 960 } });
  await p.goto("http://127.0.0.1:3000/");
  await p.locator('a.card[href$="plus-one"]').click();
  await p.locator(".choices button").first().click();
  await p.locator(".subjects button").filter({ hasText: "Physics" }).click();
  await p.getByText("Synthetic QA · Physics practice").waitFor();
  assert.equal(await p.getByText("Answer key available").count(), 0);
  const filtered = p.url();
  await p.evaluate(() => document.fonts.ready);
  await p.screenshot({
    path: dir + "/catalogue.jpg",
    quality: 84,
    fullPage: true,
  });
  await p.getByText("Open study workspace").click();
  await p.locator(".textLayer span").first().waitFor();
  await p.screenshot({ path: dir + "/workspace.jpg", quality: 84 });
  await p.getByLabel("Back to catalogue").click();
  await p.waitForURL(filtered);
  console.log("Physics pilot passed");
} finally {
  await browser.close();
}
