// US-44 real-browser check of the property detail page (/property/:id) at 3 widths, with an axe scan.
//   from frontend/:  BASE_URL=http://127.0.0.1:5173 node e2e/property-detail.e2e.mjs <screenshot folder>
// Needs the property-service on :8002 and the Vite dev server for a checkout that contains US-44 (PR #93).
// Two kinds of check, labelled in the output:
//   REAL  - one real listing, real /properties/get and /properties/availability, real MySQL. Read-only.
//   MOCK  - the same page with a controlled /properties/get (6 photos) or /properties/availability (dates taken),
//           because the real listings have one photo and the real calendar is open; the routes are fulfilled in the browser.
import assert from "node:assert/strict";
import { createRequire } from "node:module";
import { chromium } from "playwright-core";

const base = process.env.BASE_URL ?? "http://127.0.0.1:5173";
const api = process.env.PROPERTY_API ?? "http://127.0.0.1:8002";
const out = process.argv[2];
assert.ok(out, "give a folder for the screenshots");
const axeSource = createRequire(import.meta.url).resolve("axe-core/axe.min.js");

async function post(path, body) {
  const response = await fetch(api + path, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
  assert.equal(response.status, 200, `${path} answered ${response.status}`);
  return (await response.json()).data;
}
const day = (offset) => new Date(Date.now() + offset * 864e5).toISOString().slice(0, 10);
const checkIn = day(21), checkOut = day(24);
// a real listing that is free for those nights
const found = (await post("/properties/search", { city: "San Jose", check_in: checkIn, check_out: checkOut, guests: 2, sort: "rating_desc", page: 1, page_size: 1 }))[0];
assert.ok(found, "no listing free for the chosen nights");
const real = await post("/properties/get", { property_id: found.property_id });
console.log(`listing: ${real.property_id} "${real.title}" $${real.nightly_price}/night, capacity ${real.capacity}, ${real.images.length} photo(s); nights ${checkIn} to ${checkOut}\n`);

const browser = await chromium.launch({ executablePath: "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome", headless: true });
const results = [];
const ok = (name, detail = "") => { results.push(name); console.log(`ok: ${name}${detail ? ` (${detail})` : ""}`); };
const svg = (n) => `<svg xmlns="http://www.w3.org/2000/svg" width="800" height="600"><rect width="800" height="600" fill="hsl(${n * 55} 40% 70%)"/><text x="50" y="320" font-size="64" fill="#123">photo ${n}</text></svg>`;

const headerFindings = new Set();
async function axe(page, label) {
  await page.addScriptTag({ path: axeSource });
  const result = await page.evaluate(() => {
    const strip = (nodes) => nodes.map((n) => ({ target: n.target.join(" "), inHeader: !!document.querySelector(n.target[0])?.closest("header") }));
    return window.axe.run(document, { runOnly: { type: "tag", values: ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa"] } })
      .then((r) => ({ passes: r.passes.length, incomplete: r.incomplete.length, violations: r.violations.map((v) => ({ id: v.id, impact: v.impact, nodes: strip(v.nodes) })) }));
  });
  // The site header (US-42) is shared by every page and is not part of US-44: its findings are reported, not hidden, but do not fail this page.
  const own = [], shared = [];
  for (const v of result.violations) {
    const mine = v.nodes.filter((n) => !n.inHeader), theirs = v.nodes.filter((n) => n.inHeader);
    if (mine.length) own.push(`${v.id} (${v.impact}) x${mine.length}: ${mine[0].target}`);
    if (theirs.length) shared.push(`${v.id} (${v.impact}) x${theirs.length}: ${theirs[0].target}`);
  }
  for (const finding of shared) if (!headerFindings.has(finding)) { headerFindings.add(finding); console.log(`FOUND in the shared header (not US-44): ${finding}`); }
  assert.deepEqual(own, [], `axe violations on ${label}`);
  ok(`axe: no WCAG 2 A/AA violations in the page content on ${label}`, `${result.passes} rules passed, ${result.incomplete} need a human look${shared.length ? `, ${shared.length} header finding(s) reported above` : ""}`);
}

for (const [label, width, height] of [["mobile", 375, 812], ["tablet", 768, 1024], ["desktop", 1280, 800]]) {
  console.log(`\n== ${label} ${width}x${height}`);
  const ctx = await browser.newContext({ viewport: { width, height } });
  await ctx.route(/img\.example\//, (route) => route.fulfill({ contentType: "image/svg+xml", body: svg(1) }));
  const page = await ctx.newPage();
  const problems = [];
  page.on("pageerror", (e) => problems.push(`pageerror: ${e.message}`));
  // /favicon.ico is a 404 on every page (the app has no favicon file); not part of this page.
  // Also ignored: font 403s that appear only when node_modules is a symlink to another checkout (Vite refuses to serve outside its
  // root), and the 404 that the "unknown listing" step below asks for on purpose.
  let expectNotFound = false;
  page.on("console", (m) => {
    const where = m.location().url;
    if (m.type() !== "error" || where.endsWith("/favicon.ico") || where.includes("/node_modules/@fontsource/")) return;
    if (expectNotFound && where.endsWith("/properties/get")) return;
    problems.push(`console: ${m.text()} ${where}`);
  });
  const overflow = () => page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
  const url = `${base}/property/${encodeURIComponent(real.property_id)}?check_in=${checkIn}&check_out=${checkOut}&guests=2`;

  // ---- REAL listing
  await page.goto(url);
  await page.getByRole("heading", { level: 1, name: real.title }).waitFor();
  ok(`${label} REAL: title row shows the listing`, real.title);
  for (const heading of ["About this stay", "What this place offers", "Meet your host", "Reviews"]) await page.getByRole("heading", { name: heading, exact: true }).waitFor();
  ok(`${label} REAL: overview, description, amenities, host and reviews sections are present`);
  assert.ok((await overflow()) <= 0, "horizontal overflow");
  ok(`${label} REAL: no horizontal page scroll`);
  await page.screenshot({ path: `${out}/us44-${label}-real.png` });
  await axe(page, `${label} REAL page`);

  // booking card (desktop, sticky) or bottom bar and sheet (below lg)
  if (width >= 1024) {
    const card = page.getByRole("complementary", { name: "Booking" });
    await card.waitFor();
    await card.getByText("These dates are available.").waitFor();
    ok(`${label} REAL: the real availability answer for the chosen nights says available`);
    await card.getByText("Price estimate.").waitFor();
    ok(`${label} REAL: booking card shows the real availability, the price breakdown and the request button`);
    const photoBox = await page.getByRole("region", { name: "Property photos" }).getByRole("button", { name: /^Open photo 1 of 1/ }).first().boundingBox();
    const mainWidth = await page.getByRole("heading", { level: 1, name: real.title }).evaluate((el) => el.closest("section").getBoundingClientRect().width);
    assert.ok(photoBox && photoBox.width >= mainWidth * 0.95, `one photo is ${Math.round(photoBox?.width)}px wide of ${Math.round(mainWidth)}px`);
    ok(`${label} REAL: a listing with one photo fills the whole width of the gallery`, `${Math.round(photoBox.width)}px of ${Math.round(mainWidth)}px`);
    await card.getByRole("button", { name: "Request to book" }).click();
  } else {
    const bar = page.getByRole("button", { name: "Check availability" });
    await bar.waitFor();
    const barBox = await bar.boundingBox();
    assert.ok(barBox && barBox.y + barBox.height <= height + 1, "bottom bar off screen");
    ok(`${label} REAL: fixed bottom bar with the dates and "Check availability" is on screen`);
    await bar.click();
    const sheet = page.getByRole("dialog", { name: "Booking details" });
    await sheet.waitFor();
    await sheet.getByText("These dates are available.").waitFor();
    ok(`${label} REAL: the sheet shows the real availability answer: available`);
    await page.screenshot({ path: `${out}/us44-${label}-sheet.png` });
    await axe(page, `${label} booking sheet`);
    await page.keyboard.press("Escape");
    await sheet.waitFor({ state: "detached" });
    assert.equal(await page.evaluate(() => document.activeElement?.textContent?.trim()), "Check availability");
    ok(`${label} REAL: Escape closes the booking sheet and focus returns to the bar button`);
    await bar.click();
    await sheet.getByRole("button", { name: "Request to book" }).click();
  }
  await page.waitForURL(/\/(book|login)/);
  const landed = new URL(page.url());
  ok(`${label} REAL: "Request to book" carries the trip into the booking flow`, `${landed.pathname}${landed.search}`);

  // not found
  expectNotFound = true;
  await page.goto(`${base}/property/does-not-exist`);
  await page.getByText("This stay could not be found").waitFor();
  expectNotFound = false;
  ok(`${label} REAL: an unknown listing shows "This stay could not be found"`);

  // ---- MOCK (desktop): a long listing, so the page is taller than the card and "sticky" has room to work
  if (width >= 1024) {
    const rich = { ...real,
      description: Array.from({ length: 12 }, (_, i) => `Paragraph ${i + 1}. ${"A bright, quiet place close to transit and cafes. ".repeat(8)}`).join("\n\n"),
      amenities: ["wifi", "pool", "kitchen", "parking", "washer", "dryer", "tv", "heating", "air_conditioning", "gym", "hot_tub", "workspace"] };
    await page.route("**/properties/get", (route) => route.fulfill({ contentType: "application/json", body: JSON.stringify({ data: rich }) }));
    await page.goto(url);
    const card = page.getByRole("complementary", { name: "Booking" });
    await card.getByText("These dates are available.").waitFor();
    const at = async (y) => { await page.evaluate((v) => window.scrollTo(0, v), y); await page.waitForTimeout(150);
      return page.evaluate(() => { const a = document.querySelector('aside[aria-label="Booking"]'); const c = a.getBoundingClientRect();
        const r = [...a.querySelectorAll("button")].find((x) => x.textContent.includes("Request to book")).getBoundingClientRect();
        return { cardTop: Math.round(c.top), cardHeight: Math.round(c.height), requestBottom: Math.round(r.bottom) }; }); };
    const stuck = await at(1200);
    assert.ok(stuck.cardTop >= 0 && stuck.cardTop <= 130, `card top ${stuck.cardTop}`);
    ok(`${label} MOCK: the booking card sticks near the top while the long page scrolls`, `card top ${stuck.cardTop}px at scroll 1200, card height ${stuck.cardHeight}px`);
    assert.ok(stuck.requestBottom <= height, `"Request to book" ends at ${stuck.requestBottom}px but the window is ${height}px tall (card ${stuck.cardHeight}px)`);
    ok(`${label} MOCK: the request button stays in view while the card is stuck`, `button bottom ${stuck.requestBottom}px of a ${height}px window, card ${stuck.cardHeight}px high`);
    const total = await page.getByRole("complementary", { name: "Booking" }).getByText("Price estimate.").evaluate((el) => el.getBoundingClientRect().bottom);
    assert.ok(total <= height, `price note bottom ${total}`);
    ok(`${label} MOCK: the price breakdown stays in view while the card is stuck`);
    await page.unroute("**/properties/get");
  }

  // ---- MOCK: six photos and a taken range
  const six = { ...real, images: Array.from({ length: 6 }, (_, i) => ({ url: `https://img.example/${i + 1}.jpg`, alt_text: `Room view ${i + 1}` })) };
  await page.route("**/properties/get", (route) => route.fulfill({ contentType: "application/json", body: JSON.stringify({ data: six }) }));
  await page.route("**/properties/availability", (route) => route.fulfill({ contentType: "application/json", body: JSON.stringify({ data: { availability_version: 1, blocked: [], reserved: [], is_available: false, conflicting_nights: [checkIn] } }) }));
  await page.goto(url);
  await page.getByRole("heading", { level: 1, name: real.title }).waitFor();
  if (width >= 1024) {
    const card = page.getByRole("complementary", { name: "Booking" });
    await card.getByText("These dates are unavailable. Choose a different date range.").waitFor();
    assert.equal(await card.getByRole("button", { name: "Request to book" }).isEnabled(), false);
    ok(`${label} MOCK: taken dates show "These dates are unavailable" and the request button is disabled`);
  } else {
    await page.getByRole("button", { name: "Check availability" }).click();
    const sheet = page.getByRole("dialog", { name: "Booking details" });
    await sheet.getByText("These dates are unavailable. Choose a different date range.").waitFor();
    assert.equal(await sheet.getByRole("button", { name: "Request to book" }).isEnabled(), false);
    ok(`${label} MOCK: taken dates show "These dates are unavailable" in the sheet and the request button is disabled`);
    await page.keyboard.press("Escape");
    await sheet.waitFor({ state: "detached" });
  }
  const photoButtons = page.getByRole("region", { name: "Property photos" }).getByRole("button", { name: /^Open photo/ });
  assert.ok((await photoButtons.count()) >= 1);
  await page.screenshot({ path: `${out}/us44-${label}-gallery.png` });
  await photoButtons.first().click();
  const lightbox = page.getByRole("dialog", { name: /Photos of/ });
  await lightbox.waitFor();
  assert.equal(await page.evaluate(() => document.activeElement?.getAttribute("aria-label")), "Close photos");
  ok(`${label} MOCK: photo opens the lightbox with focus on "Close photos"`);
  const counter = lightbox.getByRole("status");
  const before = (await counter.innerText()).trim();
  await page.keyboard.press("ArrowRight");
  const after = (await counter.innerText()).trim();
  assert.notEqual(before, after);
  ok(`${label} MOCK: ArrowRight moves to the next photo`, `${before} -> ${after}`);
  await page.screenshot({ path: `${out}/us44-${label}-lightbox.png` });
  await axe(page, `${label} lightbox`);
  const seen = new Set();
  for (let i = 0; i < 12; i++) { await page.keyboard.press("Tab"); seen.add(await page.evaluate(() => document.activeElement?.closest('[role="dialog"]') ? "in" : "out")); }
  assert.deepEqual([...seen], ["in"]);
  ok(`${label} MOCK: Tab stays inside the lightbox (12 presses)`);
  await page.keyboard.press("Escape");
  await lightbox.waitFor({ state: "detached" });
  ok(`${label} MOCK: Escape closes the lightbox`);

  assert.deepEqual(problems, [], `browser errors: ${problems.join(" | ")}`);
  ok(`${label}: no console or page errors`);
  await ctx.close();
}
await browser.close();
console.log(`\n${results.length} checks passed; ${headerFindings.size} finding(s) in the shared header (US-42) reported above`);
