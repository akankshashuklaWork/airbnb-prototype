/** US-46 UI checks with controlled API responses; this is not a backend integration test. */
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
const requests = [];
async function open(width, mode = "populated", role = "guest") {
  const context = await browser.newContext({ viewport: { width, height: 900 }, reducedMotion: "reduce" });
  await context.addInitScript(role => sessionStorage.setItem("airbnb-prototype.session", JSON.stringify({ token: "test-token", expiresAt: Date.now() + 3600000, user: { id: `${role}-1`, role } })), role);
  const page = await context.newPage();
  page.on("pageerror", error => errors.push(error.message));
  await page.routeWebSocket("**/ws*", () => {});
  await page.route("**/properties/facets", route => route.fulfill({ json: { data: { cities: [], amenities: [], property_types: [] } } }));
  await page.route("**/properties/get", route => route.fulfill({ json: { data: { title: "Garden apartment near downtown", city: "San Jose" } } }));
  await page.route("**/analytics/**", route => route.fulfill({ status: 503, json: { error: { code: "UNAVAILABLE", message: "Activity is temporarily unavailable.", trace_id: "dashboard-analytics-trace" } } }));
  await page.route("**/hosts/get", route => route.fulfill({ json: { data: { name: "Dev Patel" } } }));
  for (const path of ["bookings/byGuest", "properties/saved", "threads/byUser"]) {
    await page.route(`**/${path}`, route => {
      const body = route.request().postDataJSON(); requests.push({ path, body });
      if (mode === "error" && path === "properties/saved") return route.fulfill({ status: 503, json: { error: { code: "UNAVAILABLE", message: "Saved listings are temporarily unavailable.", trace_id: "dashboard-test-trace" } } });
      const items = mode === "empty" ? [] : path === "bookings/byGuest" ? Array.from({ length: 3 }, (_, i) => ({ reservation_id: `stay-${body.upcoming ? "future" : "past"}-${i}`, property_id: "place-1", check_in: body.upcoming ? "2099-06-01" : "2025-06-01", check_out: body.upcoming ? "2099-06-04" : "2025-06-04", guest_count: 2, status: ["CONFIRMED", "PENDING", "CANCELLED"][i] })) : path === "properties/saved" ? [{ property_id: `saved-${body.page}`, title: body.page === 1 ? "Ocean cottage with a quiet garden and space for the whole family" : "Hillside studio", city: "Santa Cruz", state: "CA", nightly_price: 125, status: "ACTIVE" }] : [{ thread_id: "thread-1", participants: [{ user_id: "host-1", role: "host" }], property_id: "place-1", unread_count: 2, last_message: { message_text: "The keys will be ready when you arrive. Let me know if you need directions from the station.", timestamp: "2026-11-27T12:00:00Z" } }];
      return route.fulfill({ json: { data: items, page: { page: body.page, page_size: 3, total: mode === "empty" ? 0 : path === "properties/saved" ? 4 : items.length } } });
    });
  }
  await page.goto(`${base}/dashboard`);
  await page.getByRole("heading", { name: role === "guest" ? "Guest dashboard" : "This page is for guests", exact: true }).waitFor();
  if (role === "guest") {
    await page.getByRole("status", { name: "Loading upcoming" }).waitFor({ state: "hidden" });
    await page.getByRole("status", { name: "Loading saved" }).waitFor({ state: "hidden" });
    if (mode !== "empty") await page.getByText("Dev Patel", { exact: true }).waitFor();
  }
  return page;
}
async function inspect(page, name) {
  await page.evaluate(async () => { scrollTo(0, 0); await document.fonts.ready; });
  assert.equal(await page.evaluate(() => document.documentElement.scrollWidth > innerWidth), false, `${name}: overflow`);
  for (const button of await page.getByRole("region", { name: "Saved", exact: true }).getByRole("button").all()) {
    const box = await button.boundingBox();
    assert.ok(box && box.width >= 44 && box.height >= 44, `${name}: touch target`);
  }
  await page.addScriptTag({ path: require.resolve("axe-core/axe.min.js") });
  const violations = await page.evaluate(async () => (await window.axe.run(document.querySelector("main"))).violations);
  assert.deepEqual(violations.map(v => ({ id: v.id, nodes: v.nodes.map(n => n.target) })), [], `${name}: accessibility`);
  if (evidence) await page.screenshot({ path: join(evidence, `${name}.png`), fullPage: true });
  console.log(`ok ${name}: no overflow or accessibility violations`);
}
try {
  for (const [width, label] of [[1280, "desktop"], [768, "tablet"], [375, "mobile"]]) {
    const page = await open(width);
    await inspect(page, `dashboard-${label}`);
    const saved = page.getByRole("region", { name: "Saved", exact: true });
    await page.getByRole("navigation", { name: "Dashboard sections" }).getByRole("link", { name: "Saved", exact: true }).focus();
    await page.keyboard.press("Enter");
    assert.equal(new URL(page.url()).hash, "#saved");
    await saved.getByRole("button", { name: "Next", exact: true }).focus();
    await page.keyboard.press("Enter");
    await saved.getByRole("link", { name: /Hillside studio/ }).waitFor();
    assert.equal(await saved.getByRole("button", { name: "Next", exact: true }).isDisabled(), true);
    assert.equal(await page.getByRole("region", { name: "Upcoming", exact: true }).getByText("Page 2").count(), 0);
    await page.context().close();
  }
  const empty = await open(375, "empty");
  await empty.getByText("No conversations yet", { exact: true }).waitFor();
  await inspect(empty, "dashboard-empty-mobile");
  const partial = await open(375, "error");
  await partial.getByText("Saved listings are temporarily unavailable.").waitFor();
  assert.equal(await partial.getByRole("link", { name: /Dev Patel/ }).count(), 1);
  await inspect(partial, "dashboard-partial-error");
  await partial.route("**/properties/saved", route => route.fulfill({ json: { data: [], page: { page: 1, page_size: 3, total: 0 } } }));
  await partial.getByText("Activity is temporarily unavailable.").waitFor(); // the analytics section fails on its own, as the saved section does
  await partial.locator("#saved").getByRole("button", { name: "Try again", exact: true }).click();
  await partial.getByText("No saved places yet", { exact: true }).waitFor();
  const before = requests.length;
  await open(375, "empty", "host");
  assert.equal(requests.length, before, "host cannot fetch guest dashboard data");
  assert.deepEqual(errors, [], "runtime errors");
  console.log("ok keyboard section links, independent pagination, retry, host guard and zero runtime errors");
} finally { await browser.close(); }
