import { chromium } from "playwright-core";
const out = process.argv[2];
const browser = await chromium.launch({ executablePath: "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome", headless: true });
const log = (...a) => console.log(...a);
const future = (n) => new Date(Date.now() + n * 864e5).toISOString().slice(0, 10);
const focused = (p) => p.evaluate(() => document.activeElement?.getAttribute("aria-label") || document.activeElement?.closest("label,div")?.querySelector("label")?.textContent || document.activeElement?.tagName);

const ctx = await browser.newContext({ viewport: { width: 390, height: 844 }, isMobile: true, hasTouch: true, deviceScaleFactor: 2 });
const page = await ctx.newPage();
await page.goto("http://localhost:5173/");
const pill = page.getByRole("button", { name: /Where to\?/ });
const box = await pill.boundingBox();
log("390px: compact pill visible:", await pill.isVisible(), "| text:", (await pill.innerText()).trim(), `| size ${Math.round(box.width)}x${Math.round(box.height)} px`);
log("390px: desktop bar hidden:", !(await page.getByRole("search", { name: "Search stays" }).isVisible()));
log("390px: header height:", await page.locator("header").evaluate((e) => Math.round(e.getBoundingClientRect().height)), "px | brand and links on row 1, pill on row 2 (top of pill below top row:", box.y >= 60, ")");
await page.screenshot({ path: `${out}/us42-mobile-pill.png`, clip: { x: 0, y: 0, width: 390, height: 160 } });
await pill.tap();
const sheet = page.getByRole("dialog", { name: "Search stays" });
const sb = await sheet.boundingBox();
log("tap opens a sheet that covers the screen:", `${Math.round(sb.width)}x${Math.round(sb.height)} at (${sb.x},${sb.y})`, "| aria-modal:", await sheet.getAttribute("aria-modal"));
log("focus starts in:", await focused(page));
await page.screenshot({ path: `${out}/us42-mobile-sheet.png` });
const targets = await sheet.locator("input, button").evaluateAll((els) => els.map((e) => [e.getAttribute("aria-label") || e.closest("div")?.querySelector("label")?.textContent || e.textContent, Math.round(e.getBoundingClientRect().height)]));
log("touch target heights (px, 44 is the minimum):", JSON.stringify(targets));
// keyboard trap
await page.keyboard.press("Shift+Tab"); await page.keyboard.press("Shift+Tab");
log("Shift+Tab twice from the first field lands on:", await page.evaluate(() => document.activeElement?.textContent), "(wrapped to the last control)");
await page.keyboard.press("Tab");
log("Tab from the last control wraps to:", await focused(page));
// fill and search
await sheet.getByLabel("Where").fill("Lisbon");
await sheet.getByLabel("Check-in").fill(future(10));
await sheet.getByLabel("Check-out").fill(future(10));
await sheet.getByRole("button", { name: "Search", exact: true }).tap();
log("same-day dates keep the sheet open and say:", await sheet.getByRole("alert").innerText());
await sheet.getByLabel("Check-out").fill(future(12));
await sheet.getByLabel("Guests").fill("2");
await sheet.getByRole("button", { name: "Search", exact: true }).tap();
await page.waitForURL(/city=Lisbon/);
log("search wrote the address:", new URL(page.url()).search, "| sheet closed:", (await page.getByRole("dialog").count()) === 0);
log("pill now reads:", (await page.getByRole("button", { name: /Lisbon/ }).innerText()).trim());
await page.reload();
log("after a reload the pill still reads:", (await page.getByRole("button", { name: /Lisbon/ }).innerText()).trim());
await page.screenshot({ path: `${out}/us42-mobile-searched.png`, clip: { x: 0, y: 0, width: 390, height: 160 } });
await page.getByRole("button", { name: /Lisbon/ }).tap();
await page.keyboard.press("Escape");
log("Esc closes the sheet and focus returns to the pill:", (await page.getByRole("dialog").count()) === 0, "|", (await page.evaluate(() => document.activeElement?.textContent?.includes("Lisbon"))));
await ctx.close();

// small phone, short screen: the Search button must stay in view
const small = await browser.newContext({ viewport: { width: 320, height: 568 }, isMobile: true, hasTouch: true });
const sp = await small.newPage();
await sp.goto("http://localhost:5173/");
await sp.getByRole("button", { name: /Where to\?/ }).tap();
const btn = await sp.getByRole("dialog").getByRole("button", { name: "Search", exact: true }).boundingBox();
log(`320x568 (iPhone SE size): Search button fully on screen: ${btn.y + btn.height <= 568} (bottom edge ${Math.round(btn.y + btn.height)} of 568) | sideways overflow: ${await sp.evaluate(() => document.documentElement.scrollWidth > window.innerWidth)}`);
await small.close();

for (const [w, h] of [[375, 667], [768, 1024], [1023, 768], [1024, 768]]) {
  const c = await browser.newContext({ viewport: { width: w, height: h } });
  const p = await c.newPage();
  await p.goto("http://localhost:5173/");
  const compact = await p.getByRole("button", { name: /Where to\?/ }).isVisible();
  const bar = await p.getByRole("search", { name: "Search stays" }).isVisible();
  const over = await p.evaluate(() => document.documentElement.scrollWidth > window.innerWidth);
  const hh = await p.locator("header").evaluate((e) => Math.round(e.getBoundingClientRect().height));
  log(`${w}px: compact pill=${compact} | segmented bar=${bar} | sideways overflow=${over} | header height=${hh}px`);
  await c.close();
}
// signed in (longest links) on a phone
for (const role of ["guest", "host"]) {
  const c = await browser.newContext({ viewport: { width: 375, height: 667 } });
  await c.addInitScript((r) => sessionStorage.setItem("airbnb-prototype.session", JSON.stringify({ token: "t", expiresAt: Date.now() + 600000, user: { id: `${r}-1`, role: r } })), role);
  const p = await c.newPage(); await p.goto("http://localhost:5173/");
  log(`${role} signed in at 375px: sideways overflow=${await p.evaluate(() => document.documentElement.scrollWidth > window.innerWidth)} | header height=${await p.locator("header").evaluate((e) => Math.round(e.getBoundingClientRect().height))}px`);
  await c.close();
}
await browser.close();
