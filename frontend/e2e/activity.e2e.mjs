/** Controlled dashboard UI states; real service journeys are verified separately. */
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
const dates = Array.from({ length: 30 }, (_, i) => `2026-11-${String(i + 1).padStart(2, "0")}`);
const guest = { bookings_by_day: dates.map((date, i) => ({ date, count: i % 7 === 0 ? 2 : 0 })), reservation_status_summary: { PENDING: 2, CONFIRMED: 6, DECLINED: 1, REJECTED: 0, CANCELLED: 1, EXPIRED: 0 }, saved_activity: dates.map((date, i) => ({ date, saved: i % 3, unsaved: i % 2 })), avg_match_score: .82, recommendation_approvals: { APPROVED_AS_IS: 3, EDITED: 1, REJECTED: 1 } };
const host = { funnel: { views: 4, saves: 6, requests: 8, approved: 5, conversion: { view_to_request: 2, request_to_approved: .625 } }, occupancy_rate: .35, avg_nightly_price: 124.5, revenue_trend: dates.map((date, i) => ({ date, amount: i < 20 ? 200 : 300 })), cancellations: { count: 1, rate: .125 }, rating_trend: dates.map((date, i) => ({ date, avg: i === 2 ? 4 : i === 12 ? 5 : null })), response_time: { avg_minutes: 12.5, p50_minutes: 8 } };
const listing = { property_id: "property-1", host_id: "host-1", title: "Garden apartment near downtown", city: "San Jose", state: "CA", capacity: 4, nightly_price: 120, cleaning_fee: 25, status: "ACTIVE" };
async function open(width, role, path, state = {}) {
  const context = await browser.newContext({ viewport: { width, height: 900 }, reducedMotion: "reduce" });
  await context.addInitScript(role => sessionStorage.setItem("airbnb-prototype.session", JSON.stringify({ token: "controlled-test-token", expiresAt: Date.now() + 3600000, user: { id: `${role}-1`, role } })), role);
  const page = await context.newPage(); page.on("pageerror", error => errors.push(error.message));
  await page.routeWebSocket("**/ws*", () => {});
  await page.route("**/analytics/**", route => state.error ? route.fulfill({ status: 503, json: { error: { message: "Activity is temporarily unavailable.", trace_id: "controlled-activity-error" } } }) : route.fulfill({ json: { data: role === "guest" ? guest : host } }));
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
  for (const chart of await page.getByRole("figure").all()) {
    const plotBounds = await chart.locator('svg[role="group"]').evaluateAll(nodes => nodes.every(svg => {
      const width = svg.getBoundingClientRect().width;
      return width <= svg.parentElement.getBoundingClientRect().width + 1 &&
        [...svg.querySelectorAll("path, rect")].every(shape => {
          const box = shape.getBBox(); return box.x >= -1 && box.x + box.width <= width + 1;
        });
    }));
    assert.ok(plotBounds, `${name}: chart exceeds its own plot bounds`);
    const dateTicks = await chart.locator("svg text").evaluateAll(nodes => nodes.filter(node => /^(2026-11-\d\d|Nov \d+)$/.test(node.textContent)).map(node => {
      const { left, right } = node.getBoundingClientRect(); return { left, right };
    }));
    assert.ok(dateTicks.every((tick, i) => i === 0 || tick.left >= dateTicks[i - 1].right + 4), `${name}: date labels overlap`);
  }
  const statuses = page.getByRole("figure", { name: /Current reservation statuses/ });
  if (await statuses.count()) {
    for (const label of ["Requested", "Approved", "Declined", "Unavailable", "Cancelled", "Expired"]) {
      assert.equal(await statuses.getByText(label, { exact: true }).isVisible(), true, `${name}: missing status label ${label}`);
    }
  }
  await page.addScriptTag({ path: require.resolve("axe-core/axe.min.js") });
  const violations = await page.evaluate(async () => (await window.axe.run(document.querySelector("main"))).violations);
  assert.deepEqual(violations.map(v => ({ id: v.id, nodes: v.nodes.map(n => n.target) })), [], `${name}: accessibility`);
  await page.evaluate(async () => { await new Promise(requestAnimationFrame); await new Promise(requestAnimationFrame); });
  if (evidence) await page.screenshot({ path: join(evidence, `${name}.png`), fullPage: true });
  console.log(`ok ${name}: controlled data; no overflow or accessibility violations`);
}
try {
  for (const [width, size] of [[1280, "desktop"], [375, "mobile"]]) {
    const guestPage = await open(width, "guest", "/dashboard");
    await guestPage.getByText("82%").waitFor();
    await inspect(guestPage, `guest-activity-${size}`);
    const chart = guestPage.getByRole("figure", { name: /Bookings by day/ });
    await chart.getByRole("button", { name: "Show table" }).focus(); await guestPage.keyboard.press("Space");
    await chart.getByRole("rowheader", { name: dates[0] }).waitFor();
    await guestPage.getByLabel("Activity period").selectOption("7");
    assert.equal(await guestPage.getByLabel("Activity period").inputValue(), "7");
    await guestPage.context().close();
    const hostPage = await open(width, "host", "/host"); await hostPage.getByText("$124.50").waitFor();
    await inspect(hostPage, `host-activity-${size}`);
    const ratings = hostPage.getByRole("figure", { name: /Review ratings/ });
    await ratings.getByRole("button", { name: "Show table" }).click();
    assert.ok(await ratings.getByRole("table").getByText("No observation").count() > 0);
    await hostPage.context().close();

  }
  const state = { error: true }; const page = await open(375, "guest", "/dashboard", state);
  await page.getByText("Activity is temporarily unavailable.").waitFor();
  await inspect(page, "guest-activity-error-mobile");
  state.error = false; await page.getByRole("button", { name: "Try again" }).click(); await page.getByText("82%").waitFor();
  await page.context().close();
  assert.deepEqual(errors, []);
} finally { await browser.close(); }
