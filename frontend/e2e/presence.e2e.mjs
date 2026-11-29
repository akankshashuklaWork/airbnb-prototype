/** Controlled presence UI states; real service journeys are verified separately. */
import assert from "node:assert/strict";
import { createRequire } from "node:module";
import { mkdir } from "node:fs/promises";
import { join } from "node:path";
import { chromium } from "playwright-core";
const require = createRequire(import.meta.url);
const base = process.env.BASE_URL ?? "http://127.0.0.1:5173";
const evidence = process.env.EVIDENCE_DIR;
if (evidence) await mkdir(evidence, { recursive: true });
const browser = await chromium.launch({ executablePath: process.env.CHROME_PATH ?? "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome", headless: true });
const errors = [];
const listing = { property_id: "property-1", host_id: "host-1", title: "Garden apartment near downtown", city: "San Jose", state: "CA", capacity: 4, nightly_price: 120, cleaning_fee: 25, status: "ACTIVE" };
async function open(width, role, path, state = {}) {
  const context = await browser.newContext({ viewport: { width, height: 900 }, reducedMotion: "reduce" });
  await context.addInitScript(role => sessionStorage.setItem("airbnb-prototype.session", JSON.stringify({ token: "controlled-test-token", expiresAt: Date.now() + 3600000, user: { id: `${role}-1`, role } })), role);
  const page = await context.newPage(); page.on("pageerror", error => errors.push(error.message));
  await page.routeWebSocket("**/ws*", ws => {
    ws.onMessage(raw => {
      const frame = JSON.parse(raw);
      if (frame.action === "presence_join") {
        state.ws = ws;
        ws.send(JSON.stringify({ type: "presence", channel: "property:property-1", data: { count: 2 } }));
      }
    });
  });
  await page.route("**/properties/get", route => route.fulfill({ json: { data: listing } }));
  await page.route("**/properties/search", route => route.fulfill({ json: { data: [listing] } }));
  await page.route("**/properties/facets", route => route.fulfill({ json: { data: { cities: [], amenities: [], property_types: [] } } }));
  for (const path of ["/bookings/byGuest", "/properties/saved", "/threads/byUser"]) await page.route(`**${path}`, route => route.fulfill({ json: { data: [] } }));
  await page.goto(base + path);
  return page;
}
async function inspect(page, name) {
  await page.evaluate(async () => { await document.fonts.ready; await new Promise(requestAnimationFrame); await new Promise(requestAnimationFrame); scrollTo({ top: 0, behavior: "instant" }); });
  const overflow = await page.evaluate(() => document.documentElement.scrollWidth > innerWidth);
  if (overflow) {
    console.log(await page.locator("main *").evaluateAll(els => els.filter(el => el.getBoundingClientRect().right > innerWidth).map(el => ({ tag: el.tagName, cls: el.getAttribute("class"), text: el.textContent?.slice(0, 80), right: el.getBoundingClientRect().right }))));
    if (evidence) await page.screenshot({ path: join(evidence, `${name}.png`), fullPage: true });
  }
  assert.equal(overflow, false, `${name}: overflow`);
  await page.addScriptTag({ path: require.resolve("axe-core/axe.min.js") });
  const violations = await page.evaluate(async () => (await window.axe.run(document.querySelector("main"))).violations);
  assert.deepEqual(violations.map(v => ({ id: v.id, nodes: v.nodes.map(n => n.target) })), [], `${name}: accessibility`);
  await page.evaluate(async () => { await new Promise(requestAnimationFrame); await new Promise(requestAnimationFrame); });
  if (evidence) await page.screenshot({ path: join(evidence, `${name}.png`), fullPage: true });
  console.log(`ok ${name}: controlled data; no overflow or accessibility violations`);
}
try {
  for (const [width, size] of [[1280, "desktop"], [375, "mobile"]]) {
    const state = {}; const booking = await open(width, "guest", "/book/property-1", state);
    await booking.getByText("2 guests viewing · including you").waitFor();
    await inspect(booking, `booking-viewers-${size}`);
    state.ws.send(JSON.stringify({ type: "error", channel: "property:property-1", code: "PRESENCE_UNAVAILABLE" }));
    await booking.getByText("2 guests viewing · including you").waitFor({ state: "hidden" });
    assert.equal(await booking.getByRole("button", { name: "Continue" }).isEnabled(), true);
    await booking.context().close();
  }
  assert.deepEqual(errors, []);
} finally { await browser.close(); }
