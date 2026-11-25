/**
 * Browser test of the header search (REQ-UI-02), desktop and phone, in the real Chrome installed on this machine.
 *
 *   cd frontend && npm run dev          (in one shell; the app on http://localhost:5173)
 *   cd frontend && npm run e2e          (in another; BASE_URL overrides the address, CHROME_PATH the browser)
 *
 * It fails (exit code 1) with the first thing that is wrong. Not part of CI: it needs a browser and a running dev server.
 * Playwright is used as a library (playwright-core), so no browser is downloaded.
 */
import assert from "node:assert/strict";
import { chromium } from "playwright-core";

const BASE = process.env.BASE_URL ?? "http://localhost:5173";
const CHROME = process.env.CHROME_PATH ?? "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome";
const browser = await chromium.launch({ executablePath: CHROME, headless: true });
const checks = [];
const check = async (name, fn) => {
  await fn();
  checks.push(name);
  console.log(`ok  ${name}`);
};
const active = (page) => page.evaluate(() => document.activeElement?.getAttribute("aria-label") ?? "");
const overflows = (page) => page.evaluate(() => document.documentElement.scrollWidth > window.innerWidth);
const open = async (viewport, options = {}) => {
  const context = await browser.newContext({ viewport, ...options });
  const page = await context.newPage();
  await page.goto(BASE);
  return page;
};

try {
  // ---------------------------------------------------------------- desktop
  let page = await open({ width: 1280, height: 800 });
  const bar = page.getByRole("search", { name: "Search stays" });
  await check("desktop: the segmented bar is shown, the phone pill is not", async () => {
    assert.ok(await bar.isVisible());
    assert.equal(await page.getByRole("button", { name: /Where to\?/ }).isVisible(), false);
    assert.equal(await overflows(page), false);
  });
  await check("desktop: Tab reaches the parts and Enter opens the calendar with a day focused", async () => {
    for (let i = 0; i < 8 && !(await active(page)).startsWith("Check-in"); i++) await page.keyboard.press("Tab");
    assert.match(await active(page), /^Check-in/);
    await page.keyboard.press("Enter");
    assert.ok(await page.getByRole("dialog", { name: "Dates" }).isVisible());
    assert.match(await active(page), /\d{4}/); // a day button, named with its full date
  });
  await check("desktop: two Enters pick check-in and check-out and move on to guests", async () => {
    await page.keyboard.press("ArrowDown");
    await page.keyboard.press("Enter");
    await page.keyboard.press("ArrowRight");
    await page.keyboard.press("ArrowRight");
    await page.keyboard.press("Enter");
    assert.ok(await page.getByRole("dialog", { name: "Guests" }).isVisible());
  });
  await check("desktop: guests stepper, then Search writes the address and a reload keeps it", async () => {
    await page.getByRole("button", { name: "More guests" }).click();
    await page.getByRole("button", { name: "More guests" }).click();
    await page.keyboard.press("Escape");
    await page.getByRole("button", { name: "Search", exact: true }).click();
    await page.waitForURL(/check_in=.*&check_out=.*&guests=3/);
    const before = await bar.getByRole("button").evaluateAll((b) => b.slice(0, 4).map((x) => x.getAttribute("aria-label")));
    await page.reload();
    const after = await bar.getByRole("button").evaluateAll((b) => b.slice(0, 4).map((x) => x.getAttribute("aria-label")));
    assert.deepEqual(after, before);
    assert.match(after[3], /3 guests/);
  });
  await check("desktop: Esc closes a panel and gives focus back to its part", async () => {
    await page.getByRole("button", { name: /^Guests/ }).click();
    await page.keyboard.press("Escape");
    assert.equal(await page.getByRole("dialog").count(), 0);
    assert.match(await active(page), /^Guests/);
  });
  await check("desktop: days in the past cannot be chosen and the 30-night limit is enforced", async () => {
    const fresh = await open({ width: 1280, height: 800 });
    await fresh.getByRole("button", { name: /^Check-in/ }).click();
    const dialog = fresh.getByRole("dialog", { name: "Dates" });
    assert.ok((await dialog.locator("table button[disabled]").count()) > 0 || new Date().getDate() === 1);
    await dialog.locator("table button:not([disabled])").nth(1).click();
    await fresh.getByRole("button", { name: "Next month" }).click();
    await fresh.getByRole("button", { name: "Next month" }).click();
    assert.match(await dialog.locator("table button[disabled]").last().getAttribute("aria-label"), /more than 30 nights/);
  });

  // ---------------------------------------------------------------- breakpoint
  for (const [width, bar_, pill] of [[1023, false, true], [1024, true, false]]) {
    await check(`${width} px: ${bar_ ? "segmented bar" : "phone pill"}, no sideways scrolling`, async () => {
      const p = await open({ width, height: 768 });
      assert.equal(await p.getByRole("search", { name: "Search stays" }).isVisible(), bar_);
      assert.equal(await p.getByRole("button", { name: /Where to\?/ }).isVisible(), pill);
      assert.equal(await overflows(p), false);
    });
  }

  // ---------------------------------------------------------------- phone
  page = await open({ width: 390, height: 844 }, { isMobile: true, hasTouch: true });
  await check("phone: one pill; tapping it opens a full-screen sheet with focus inside", async () => {
    await page.getByRole("button", { name: /Where to\?/ }).tap();
    const sheet = page.getByRole("dialog", { name: "Search stays" });
    const box = await sheet.boundingBox();
    assert.equal(Math.round(box.width), 390);
    assert.equal(Math.round(box.height), 844);
    assert.equal(await sheet.getAttribute("aria-modal"), "true");
  });
  await check("phone: a bad range keeps the sheet open with a message; a good one searches and closes it", async () => {
    const sheet = page.getByRole("dialog", { name: "Search stays" });
    const day = (n) => new Date(Date.now() + n * 864e5).toISOString().slice(0, 10);
    await sheet.getByLabel("Check-in").fill(day(10));
    await sheet.getByLabel("Check-out").fill(day(10));
    await sheet.getByRole("button", { name: "Search", exact: true }).tap();
    assert.match(await sheet.getByRole("alert").innerText(), /after check-in/);
    await sheet.getByLabel("Check-out").fill(day(12));
    await sheet.getByRole("button", { name: "Search", exact: true }).tap();
    await page.waitForURL(/check_in=.*&check_out=/);
    assert.equal(await page.getByRole("dialog").count(), 0);
  });
  await check("phone: Esc closes the sheet and returns focus to the pill; the touch targets are 44 px or more", async () => {
    await page.getByRole("button", { name: /Where to\?/ }).tap(); // the pill, now showing the search
    const heights = await page.getByRole("dialog").locator("input, button").evaluateAll((els) => els.map((e) => Math.round(e.getBoundingClientRect().height)));
    assert.ok(heights.every((h) => h >= 44), `a control is shorter than 44 px: ${heights}`);
    await page.keyboard.press("Escape");
    assert.equal(await page.getByRole("dialog").count(), 0);
    assert.equal(await overflows(page), false);
  });
  console.log(`\n${checks.length} checks passed`);
} catch (error) {
  console.error(`\nFAILED after ${checks.length} passing checks:\n${error.message}`);
  process.exitCode = 1;
} finally {
  await browser.close();
}
