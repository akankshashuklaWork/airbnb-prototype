/** US-45 browser checks against controlled API responses, not a Kafka/MySQL integration test.
 * Start Vite, then run: node e2e/booking.e2e.mjs
 * EVIDENCE_DIR optionally saves screenshots outside the repository.
 */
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
const listing = { property_id: "property-1", title: "Garden apartment near downtown", city: "San Jose", state: "CA", capacity: 4, nightly_price: 120, cleaning_fee: 35, status: "ACTIVE" };
const trip = { property_id: "property-1", check_in: "2099-06-01", check_out: "2099-06-04", guest_count: 2 };
const price = { nights: 3, nightly_price: 120, subtotal: 360, cleaning_fee: 35, service_fee: 36, total: 431, currency: "USD" };
const reservation = { ...trip, reservation_id: "reservation-1", guest_message: "Arriving around six.", status: "PENDING", price_breakdown: price, history: [] };
const bookingUrl = `${base}/book/property-1?check_in=${trip.check_in}&check_out=${trip.check_out}&guests=2`;
const requests = [];
const errors = [];
let failRequest = false;
let status = "PENDING";
let reads = 0;

async function open(viewport) {
  const context = await browser.newContext({ viewport });
  await context.addInitScript(() => {
    sessionStorage.setItem("airbnb-prototype.session", JSON.stringify({ token: "test-token", expiresAt: Date.now() + 3600000, user: { id: "guest-1", role: "guest" } }));
  });
  const page = await context.newPage();
  page.on("pageerror", error => errors.push(error.message));
  await page.route("**/properties/get", route => route.fulfill({ json: { data: listing } }));
  await page.route("**/properties/facets", route => route.fulfill({ json: { data: { cities: [], amenities: [], property_types: [] } } }));
  await page.route("**/bookings/request", async route => {
    requests.push({ body: route.request().postDataJSON(), key: route.request().headers()["idempotency-key"] });
    await route.fulfill(failRequest ? { status: 503, json: { error: { code: "UNAVAILABLE", message: "Please try sending again." } } } : { status: 202, json: { data: { reservation_id: "reservation-1", status: "PROCESSING" } } });
  });
  await page.route("**/bookings/get", route => route.fulfill(++reads === 1
    ? { status: 404, json: { error: { code: "RESERVATION_NOT_FOUND", message: "Still processing" } } }
    : { json: { data: { ...reservation, status, price_breakdown: status === "REJECTED" ? {} : price, history: status === "REJECTED" ? [{ to_status: "REJECTED", reason: "DATES_UNAVAILABLE" }] : [] } } }));
  await page.goto(bookingUrl);
  await page.getByRole("heading", { name: "Review your trip" }).waitFor();
  return page;
}
async function inspect(page, name) {
  assert.equal(await page.evaluate(() => document.documentElement.scrollWidth > innerWidth), false, `${name}: horizontal overflow`);
  await page.addScriptTag({ path: require.resolve("axe-core/axe.min.js") });
  const violations = await page.evaluate(async () => (await window.axe.run(document)).violations);
  assert.deepEqual(violations.map(v => ({ id: v.id, impact: v.impact, nodes: v.nodes.map(n => n.target) })), [], `${name}: accessibility`);
  if (evidence) {
    await page.evaluate(async () => {
      scrollTo(0, 0);
      await document.fonts.ready;
      await new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve)));
    });
    await page.screenshot({ path: join(evidence, `${name}.png`), fullPage: true });
    if (name === "booking-mobile-confirm" || name === "booking-mobile-rejected") {
      const action = page.getByRole("button", { name: name.endsWith("confirm") ? "Request to book" : "Plan another stay" });
      await action.evaluate(el => el.scrollIntoView({ block: "center" }));
      await action.click({ trial: true });
      await page.screenshot({ path: join(evidence, `${name}-actions.png`) });
    }
  }
  console.log(`ok ${name}: no overflow or accessibility violations`);
}
async function advance(page) {
  await page.getByRole("button", { name: "Continue", exact: true }).focus();
  await page.keyboard.press("Enter");
  await page.getByLabel("Message to your host (optional)").fill("Arriving around six.");
  await page.getByRole("button", { name: "Continue", exact: true }).focus();
  await page.keyboard.press("Enter");
  assert.equal(await page.getByRole("heading", { name: "Confirm and request" }).evaluate(el => el === document.activeElement), true);
}

try {
  let page = await open({ width: 1280, height: 900 });
  assert.equal(await page.getByText("$431.00", { exact: true }).isVisible(), true);
  await inspect(page, "booking-desktop-review");
  await advance(page);
  await inspect(page, "booking-desktop-confirm");
  failRequest = true;
  await page.getByRole("button", { name: "Request to book" }).click();
  await page.getByText("Please try sending again.").waitFor();
  await page.reload();
  failRequest = false;
  await page.getByRole("button", { name: "Retry request" }).click();
  await page.getByRole("heading", { name: "Waiting for your host" }).waitFor();
  assert.deepEqual(requests[0], requests[1], "retry after reload preserves key and body");
  assert.ok(requests[0].key);
  await inspect(page, "booking-desktop-status");
  await page.context().close();

  page = await open({ width: 768, height: 1024 });
  await inspect(page, "booking-tablet-review");
  await advance(page);
  await inspect(page, "booking-tablet-confirm");
  await page.getByRole("button", { name: "Request to book" }).press("Enter");
  await page.getByRole("heading", { name: "Waiting for your host" }).waitFor();
  await inspect(page, "booking-tablet-status");
  await page.context().close();

  page = await open({ width: 375, height: 812 });
  assert.equal(await page.getByText("$431.00", { exact: true }).isVisible(), false, "mobile summary initially collapsed");
  await page.locator("summary").click();
  assert.equal(await page.getByText("$431.00", { exact: true }).isVisible(), true);
  await inspect(page, "booking-mobile-review");
  await advance(page);
  await inspect(page, "booking-mobile-confirm");
  status = "REJECTED";
  await page.getByRole("button", { name: "Request to book" }).click();
  await page.getByText("These dates just got booked").waitFor();
  assert.equal(await page.getByText("Final price", { exact: true }).count(), 0);
  await inspect(page, "booking-mobile-rejected");
  assert.deepEqual(errors, [], "no uncaught browser errors");
  console.log("PASS: keyboard flow, desktop/mobile layout, accessibility, retry across refresh, server status and rejection.");
} finally {
  await browser.close();
}
