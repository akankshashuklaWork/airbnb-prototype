/**
 * Checks the marketplace-style polish (category strip, photo carousel on cards, heart button, amenity icons, header) in real
 * Chrome: axe-core (WCAG A/AA plus best practice, colour contrast included) on the whole page, horizontal overflow, 44 px touch
 * targets for the new controls, the keyboard path through the carousel, and the contrast of the white heart icon over each
 * card's real photo. Home and property detail use the REAL property-service; /design uses the page's generated demo photos.
 *
 *   BASE_URL=http://127.0.0.1:5174 node e2e/marketplace-polish.e2e.mjs
 */
import assert from "node:assert/strict";
import { createRequire } from "node:module";
import { chromium } from "playwright-core";

const require = createRequire(import.meta.url);
const base = process.env.BASE_URL ?? "http://127.0.0.1:5173";
assert.ok(["localhost", "127.0.0.1"].includes(new URL(base).hostname), "local only");
const browser = await chromium.launch({ executablePath: process.env.CHROME_PATH ?? "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome", headless: true });
const findings = [];
const note = (message) => { findings.push(message); console.log(`FINDING: ${message}`); };

async function open(path, width) {
  const context = await browser.newContext({ viewport: { width, height: width < 700 ? 800 : 900 }, reducedMotion: "reduce" });
  await context.routeWebSocket("**/ws*", () => {});   // no gateway is needed for these pages
  const page = await context.newPage();
  const problems = [];
  page.on("pageerror", (error) => problems.push(`page error: ${error.message}`));
  page.on("response", (response) => { if (response.status() >= 400 && !/favicon|@fontsource/.test(response.url())) problems.push(`HTTP ${response.status()} ${new URL(response.url()).pathname}`); });
  await page.goto(base + path, { waitUntil: "domcontentloaded" });
  return { page, context, problems };
}

async function inspect(page, label, width, problems) {
  await page.waitForLoadState("networkidle").catch(() => {});
  await page.waitForTimeout(500);
  const overflow = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
  await page.addScriptTag({ path: require.resolve("axe-core/axe.min.js") });
  const violations = await page.evaluate(async () => (await window.axe.run(document.body)).violations
    .map((v) => ({ id: v.id, impact: v.impact, nodes: v.nodes.length, sample: v.nodes[0]?.target?.join(" ").slice(0, 90) })));
  const serious = violations.filter((v) => ["serious", "critical"].includes(v.impact));
  console.log(`${overflow <= 0 && !serious.length && !problems.length ? "ok" : "CHECK"}: ${label} @${width}: overflow ${overflow}px, axe ${violations.length} violation(s) (${serious.length} serious/critical), ${problems.length} problem(s)`);
  for (const v of violations) note(`${label} @${width}: axe ${v.id} (${v.impact}) x${v.nodes} e.g. ${v.sample}`);
  for (const p of [...new Set(problems)]) note(`${label} @${width}: ${p}`);
  if (overflow > 0) note(`${label} @${width}: horizontal overflow ${overflow}px`);
}

// 1. Home with the real catalogue
for (const width of [375, 768, 1280]) {
  const { page, context, problems } = await open("/", width);
  await page.getByRole("group", { name: "Property categories" }).waitFor({ timeout: 20000 });
  await page.locator("ul[aria-label='Search results'] li").first().waitFor({ timeout: 20000 });
  await inspect(page, "home", width, problems);
  const small = await page.evaluate(() => [...document.querySelectorAll("[aria-label='Property categories'] button, ul[aria-label='Search results'] button")]
    .filter((el) => { const r = el.getBoundingClientRect(); return r.width > 0 && (r.width < 44 || r.height < 44); })
    .map((el) => `${(el.getAttribute("aria-label") || el.textContent).trim().slice(0, 40)} ${Math.round(el.getBoundingClientRect().width)}x${Math.round(el.getBoundingClientRect().height)}`));
  if (small.length) note(`home @${width}: controls under 44 px: ${small.slice(0, 4).join("; ")}`);
  if (width === 375) {
    // 2. Heart button contrast over each card's real photo: sample the circle's pixels (ring near its edge) and compare with white.
    const hearts = page.locator("ul[aria-label='Search results'] li button[aria-label^='Save'], ul[aria-label='Search results'] li button[aria-label^='Remove']");
    const count = Math.min(await hearts.count(), 12);
    const ratios = [];
    for (let i = 0; i < count; i++) {
      const shot = await hearts.nth(i).screenshot();
      const ratio = await page.evaluate(async (b64) => {
        const img = new Image(); img.src = `data:image/png;base64,${b64}`; await img.decode();
        const c = document.createElement("canvas"); c.width = img.width; c.height = img.height;
        const g = c.getContext("2d"); g.drawImage(img, 0, 0);
        const lin = (v) => { v /= 255; return v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4; };
        let sum = 0, n = 0; const r = img.width / 2;
        for (let y = 0; y < img.height; y++) for (let x = 0; x < img.width; x++) {
          const d = Math.hypot(x - r, y - r);
          if (d > r * 0.62 && d < r * 0.9) { const [R, G, B] = g.getImageData(x, y, 1, 1).data; sum += 0.2126 * lin(R) + 0.7152 * lin(G) + 0.0722 * lin(B); n++; }
        }
        return (1.05) / (sum / n + 0.05);
      }, shot.toString("base64"));
      ratios.push(Number(ratio.toFixed(2)));
    }
    console.log(`heart icon (white) contrast over its circle on ${count} real cards: min ${Math.min(...ratios)}, values ${ratios.join(", ")}`);
    if (Math.min(...ratios) < 3) note(`home @375: the white heart icon has contrast below 3:1 on ${ratios.filter((r) => r < 3).length} of ${count} cards (WCAG 1.4.11 non-text contrast); min ${Math.min(...ratios)}`);
  }
  await context.close();
}

// 3. Category strip: keyboard selects a category and the results change
{
  const { page, context, problems } = await open("/", 1280);
  await page.getByRole("group", { name: "Property categories" }).waitFor({ timeout: 20000 });
  const tabs = page.getByRole("group", { name: "Property categories" }).getByRole("button");
  await page.waitForFunction(() => document.querySelectorAll("[aria-label='Property categories'] button").length >= 2, null, { timeout: 20000 });
  const count = await tabs.count();
  assert.ok(count >= 2, "category tabs");
  await tabs.nth(1).focus();
  const outline = await tabs.nth(1).evaluate((el) => getComputedStyle(el).outlineStyle + " " + getComputedStyle(el).outlineWidth + " / box-shadow " + getComputedStyle(el).boxShadow.slice(0, 40));
  await page.keyboard.press("Enter");
  await page.waitForURL(/property_type=/, { timeout: 10000 });
  await page.waitForFunction(() => document.querySelectorAll("[aria-label='Property categories'] button")[1]?.getAttribute("aria-pressed") === "true", null, { timeout: 10000 });
  assert.equal(await tabs.nth(0).getAttribute("aria-pressed"), "false");
  console.log(`ok: keyboard: Enter on the second category tab selects it (aria-pressed, address now ${new URL(page.url()).search}); focus style: ${outline}`);
  await inspect(page, "home-category-selected", 1280, problems);
  await context.close();
}

// 4. /design: the generated 3-photo demo card (carousel) and the category strip demo
for (const width of [375, 768, 1280]) {
  const { page, context, problems } = await open("/design", width);
  await page.getByRole("heading", { name: "Design system" }).waitFor({ timeout: 15000 });
  await inspect(page, "design", width, problems);
  if (width === 375) {
    const next = page.getByRole("button", { name: /^Next photo of/ }).first();
    await next.scrollIntoViewIfNeeded();
    const box = await next.boundingBox();
    if (box.width < 44 || box.height < 44) note(`design @375: carousel Next is ${Math.round(box.width)}x${Math.round(box.height)}`);
    // keyboard only: focus Next, Enter twice, the live text announces the position
    await next.focus();
    const status = next.locator("xpath=ancestor::*[contains(@class,'group')][1]").locator("[role=status]").first();
    await page.keyboard.press("Enter");
    const after1 = (await status.textContent()) ?? "";
    await page.keyboard.press("Enter");
    const after2 = (await status.textContent()) ?? "";
    console.log(`${/2 of 3/.test(after1) && /3 of 3/.test(after2) ? "ok" : "CHECK"}: keyboard carousel: Enter on Next announces "${after1.trim()}" then "${after2.trim()}"`);
    if (!/2 of 3/.test(after1) || !/3 of 3/.test(after2)) note(`design @375: the carousel did not announce the photo position (${after1.trim()} / ${after2.trim()})`);
  }
  await context.close();
}

// 5. Property detail: amenity icons and the photo button on a real listing
{
  const search = await fetch("http://127.0.0.1:8002/properties/search", { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify({ page: 1, page_size: 1 }) }).then((r) => r.json());
  const id = search.data[0].property_id;
  for (const width of [375, 768, 1280]) {
    const { page, context, problems } = await open(`/property/${id}`, width);
    await page.getByRole("heading", { level: 1 }).waitFor({ timeout: 20000 });
    await inspect(page, "property-detail", width, problems);
    if (width === 375) {
      const photo = page.getByRole("button", { name: /Show all photos|Show photos/i }).first();
      if (await photo.count()) { const b = await photo.boundingBox(); if (b.height < 44) note(`property-detail @375: "Show all photos" is ${Math.round(b.height)} px high`); }
    }
    await context.close();
  }
}
await browser.close();
console.log(`\n${findings.length} finding(s)`);
process.exitCode = findings.length ? 1 : 0;
