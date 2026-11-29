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
const listing = { property_id: "property-1", host_id: "host-1", title: "Garden apartment near downtown", description: "A quiet city stay", property_type: "APARTMENT", city: "San Jose", state: "CA", country: "US", capacity: 4, bedrooms: 2, bathrooms: 1, nightly_price: 120, cleaning_fee: 25, rating: 0, review_count: 0, amenities: [], images: [], status: "ACTIVE", instant_book: false };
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
  await page.route("**/hosts/get", route => route.fulfill({ json: { data: { name: "Morgan Host", profile_photo_url: null, verification_status: "VERIFIED", host_since: "2020-01-01", response_rate: 0.9, response_time: 60 } } }));
  await page.route("**/properties/availability", route => route.fulfill({ json: { data: { availability_version: 1, is_available: true, conflicting_nights: [] } } }));
  await page.route("**/reviews/byProperty", route => route.fulfill({ json: { data: [], summary: { count: 0, average: null }, page: { page: 1, page_size: 5, total: 0 } } }));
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
    const detailState = {};
    const detail = await open(width, "guest", "/property/property-1?check_in=2099-06-01&check_out=2099-06-04&guests=2", detailState);
    await detail.getByText("2 guests viewing · including you").waitFor();
    await inspect(detail, `property-viewers-${size}`);
    detailState.ws.send(JSON.stringify({ type: "error", channel: "property:property-1", code: "PRESENCE_UNAVAILABLE" }));
    await detail.getByText("2 guests viewing · including you").waitFor({ state: "hidden" });
    if (width < 1024) await detail.getByRole("button", { name: "Check availability", exact: true }).click();
    const bookingAction = detail.getByRole("button", { name: "Request to book", exact: true });
    assert.equal(await bookingAction.isEnabled(), true);
    await detail.context().close();
  }
  assert.deepEqual(errors, []);
} finally { await browser.close(); }
