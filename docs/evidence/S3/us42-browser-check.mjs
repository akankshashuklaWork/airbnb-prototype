import { chromium } from "playwright-core";
const out = process.argv[2];
const browser = await chromium.launch({ executablePath: "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome", headless: true });
const log = (...a) => console.log(...a);
const future = (n) => new Date(Date.now() + n * 864e5).toISOString().slice(0, 10);

// ---- desktop 1280: keyboard-only flow
let ctx = await browser.newContext({ viewport: { width: 1280, height: 800 } });
let page = await ctx.newPage();
await page.goto("http://localhost:5173/");
const bar = page.getByRole("search", { name: "Search stays" });
log("1280px: search bar visible:", await bar.isVisible(), "| segments:", await bar.getByRole("button").evaluateAll((b) => b.map((x) => x.getAttribute("aria-label"))));
await page.screenshot({ path: `${out}/us42-desktop-closed.png`, clip: { x: 0, y: 0, width: 1280, height: 120 } });
// skip link is first, then brand, then segments: Tab until the Where segment has focus
for (let i = 0; i < 6 && !(await page.evaluate(() => document.activeElement?.getAttribute("aria-label")?.startsWith("Where"))); i++) await page.keyboard.press("Tab");
log("Tab reached the Where segment:", await page.evaluate(() => document.activeElement?.getAttribute("aria-label")));
await page.keyboard.press("Enter");
log("Enter opened the Where panel, focus is in:", await page.evaluate(() => document.activeElement?.getAttribute("aria-label")));
await page.keyboard.type("San Jose");
await page.keyboard.press("Enter");
log("Enter in Where moved focus to:", await page.evaluate(() => document.activeElement?.getAttribute("aria-label")));
await page.screenshot({ path: `${out}/us42-desktop-open.png`, clip: { x: 0, y: 0, width: 1280, height: 260 } });
await page.keyboard.press("Escape");
log("Esc closed the panel (dialogs open: " + (await page.getByRole("dialog").count()) + "), focus back on:", await page.evaluate(() => document.activeElement?.getAttribute("aria-label")));
await page.keyboard.press("Tab"); await page.keyboard.press("Tab");
log("Tab x2 reached:", await page.evaluate(() => document.activeElement?.getAttribute("aria-label")), "(Check-in -> Check-out -> next is Guests)");
await page.getByRole("button", { name: /^Check-in/ }).click();
await page.getByLabel("Check-in date").fill(future(10));
log("picking check-in advanced to the check-out panel:", await page.getByLabel("Check-out date").isVisible());
await page.getByLabel("Check-out date").fill(future(13));
log("picking check-out advanced to the guests panel:", await page.getByRole("dialog", { name: "Guests" }).isVisible());
await page.getByRole("button", { name: "More guests" }).click(); await page.getByRole("button", { name: "More guests" }).click();
await page.keyboard.press("Escape");
await page.getByRole("button", { name: "Search", exact: true }).click();
await page.waitForURL(/city=San\+Jose/);
log("Search wrote the address:", new URL(page.url()).pathname + new URL(page.url()).search);
log("pill now reads:", await bar.getByRole("button").evaluateAll((b) => b.slice(0, 4).map((x) => x.getAttribute("aria-label"))));
await page.reload();
log("after a reload the search is still there:", await bar.getByRole("button").evaluateAll((b) => b.slice(0, 4).map((x) => x.getAttribute("aria-label"))));
await page.screenshot({ path: `${out}/us42-desktop-searched.png`, clip: { x: 0, y: 0, width: 1280, height: 120 } });
// wrong dates
await page.getByRole("button", { name: /^Check-in/ }).click();
await page.getByLabel("Check-in date").fill(future(20));
await page.getByLabel("Check-out date").fill(future(20)); // same day
await page.keyboard.press("Escape");
await page.getByRole("button", { name: "Search", exact: true }).click();
log("same-day dates show the problem:", await page.getByRole("alert").first().innerText(), "| address unchanged:", page.url().includes(`check_in=${future(10)}`));
const wide = await page.evaluate(() => document.documentElement.scrollWidth > window.innerWidth);
log("horizontal scroll at 1280:", wide);
// ---- 1024 (lg boundary), 768 and 390: no overflow, header usable
for (const [w, h] of [[1024, 768], [768, 1024], [390, 844], [375, 667]]) {
  const c2 = await browser.newContext({ viewport: { width: w, height: h } });
  const p2 = await c2.newPage();
  await p2.goto("http://localhost:5173/");
  const visible = await p2.getByRole("search", { name: "Search stays" }).isVisible();
  const overflow = await p2.evaluate(() => document.documentElement.scrollWidth > window.innerWidth);
  const headerH = await p2.locator("header").evaluate((e) => Math.round(e.getBoundingClientRect().height));
  log(`${w}px: search bar visible=${visible} | page overflows sideways=${overflow} | header height=${headerH}px`);
  if (w === 1024) await p2.screenshot({ path: `${out}/us42-1024.png`, clip: { x: 0, y: 0, width: 1024, height: 120 } });
  await c2.close();
}
await browser.close();
