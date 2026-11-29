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
const review = { review_id: "review-1", reservation_id: "stay-past-0", property_id: "place-1", guest_id: "guest-1", host_id: "host-1", rating: 5, review_text: "A peaceful stay near downtown.", created_datetime: "2025-06-05T12:00:00Z", response_text: "Thank you for visiting!", response_datetime: "2025-06-06T12:00:00Z" };
const reviews = [review, { ...review, review_id: "review-2", reservation_id: "stay-past-2", review_text: "My review remains available after cancellation.", response_text: null, response_datetime: null }];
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
  await page.route("**/reviews/byProperty", route => mode === "review-error" ? route.fulfill({ status: 503, json: { error: { code: "UNAVAILABLE", message: "Reviews are temporarily unavailable.", trace_id: "dashboard-reviews-trace" } } }) : route.fulfill({ json: { data: reviews, page: { page: 1, page_size: 50, total: reviews.length } } }));
  for (const path of ["bookings/byGuest", "properties/saved", "threads/byUser"]) {
    await page.route(`**/${path}`, route => {
      const body = route.request().postDataJSON(); requests.push({ path, body });
      if (mode === "error" && path === "properties/saved") return route.fulfill({ status: 503, json: { error: { code: "UNAVAILABLE", message: "Saved listings are temporarily unavailable.", trace_id: "dashboard-test-trace" } } });
      const items = mode === "empty" ? [] : path === "bookings/byGuest" ? Array.from({ length: body.upcoming || body.page === 1 ? 3 : 1 }, (_, index) => { const i = (body.page - 1) * 3 + index; return { reservation_id: `stay-${body.upcoming ? "future" : "past"}-${i}`, property_id: "place-1", guest_id: "guest-1", check_in: body.upcoming ? "2099-06-01" : "2025-06-01", check_out: body.upcoming ? "2099-06-04" : "2025-06-04", guest_count: 2, status: ["CONFIRMED", "PENDING", "CANCELLED", "CONFIRMED"][i] }; }) : path === "properties/saved" ? [{ property_id: `saved-${body.page}`, title: body.page === 1 ? "Ocean cottage with a quiet garden and space for the whole family" : "Hillside studio", city: "Santa Cruz", state: "CA", nightly_price: 125, status: "ACTIVE" }] : [{ thread_id: "thread-1", participants: [{ user_id: "host-1", role: "host" }], property_id: "place-1", unread_count: 2, last_message: { message_text: "The keys will be ready when you arrive. Let me know if you need directions from the station.", timestamp: "2026-11-27T12:00:00Z" } }];
      return route.fulfill({ json: { data: items, page: { page: body.page, page_size: 3, total: mode === "empty" ? 0 : (path === "properties/saved" || (path === "bookings/byGuest" && !body.upcoming)) ? 4 : items.length } } });
    });
  }
  await page.goto(`${base}/dashboard`);
  await page.getByRole("heading", { name: role === "guest" ? "Guest dashboard" : "This page is for guests", exact: true }).waitFor();
  if (role === "guest") {
    await page.getByRole("status", { name: "Loading upcoming" }).waitFor({ state: "hidden" });
    await page.getByRole("status", { name: "Loading saved" }).waitFor({ state: "hidden" });
    await page.getByRole("status", { name: "Loading reviews", exact: true }).waitFor({ state: "hidden" });
    if (mode !== "empty") {
      await page.getByText("Dev Patel", { exact: true }).waitFor();
      if (mode !== "review-error") await page.getByText(review.review_text, { exact: true }).waitFor();
    }
  }
  return page;
}
async function inspect(page, name) {
  await page.evaluate(async () => { scrollTo(0, 0); await document.fonts.ready; });
  assert.equal(await page.evaluate(() => document.documentElement.scrollWidth > innerWidth), false, `${name}: overflow`);
  for (const button of await page.locator("#saved button, #reviews button").all()) {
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
    const reviewSection = page.getByRole("region", { name: "Reviews", exact: true });
    assert.equal(await reviewSection.getByText(review.response_text, { exact: true }).count(), 1);
    assert.equal(await reviewSection.getByText(reviews[1].review_text, { exact: true }).count(), 1);
    const ids = await page.locator("[id]").evaluateAll(elements => elements.map(element => element.id));
    assert.equal(new Set(ids).size, ids.length, "review cards do not duplicate document IDs");
    await page.getByRole("navigation", { name: "Dashboard sections" }).getByRole("link", { name: "Saved", exact: true }).focus();
    await page.keyboard.press("Enter");
    assert.equal(new URL(page.url()).hash, "#saved");
    await saved.getByRole("button", { name: "Next", exact: true }).focus();
    await page.keyboard.press("Enter");
    await saved.getByRole("link", { name: /Hillside studio/ }).waitFor();
    assert.equal(await saved.getByRole("link", { name: /Hillside studio/ }).getAttribute("href"), "/property/saved-2");
    assert.equal(await saved.getByRole("button", { name: "Next", exact: true }).isDisabled(), true);
    assert.equal(await page.getByRole("region", { name: "Upcoming", exact: true }).getByText("Page 2").count(), 0);
    await reviewSection.getByRole("button", { name: "Next", exact: true }).focus();
    await page.keyboard.press("Enter");
    await reviewSection.getByRole("link", { name: "Review this stay", exact: true }).waitFor();
    assert.equal(await reviewSection.getByRole("link", { name: "Review this stay", exact: true }).getAttribute("href"), "/trips/stay-past-3#review");
    assert.equal(await reviewSection.getByText("Page 2 · 4 past stays", { exact: true }).count(), 1);
    assert.equal(await reviewSection.getByRole("button", { name: "Next", exact: true }).isDisabled(), true);
    assert.equal(await page.getByRole("region", { name: "History", exact: true }).getByText("Page 1 · 4 total", { exact: true }).count(), 1);
    await page.context().close();
  }
  const empty = await open(375, "empty");
  await empty.getByText("No conversations yet", { exact: true }).waitFor();
  await empty.getByText("No past stays to review yet", { exact: true }).waitFor();
  await inspect(empty, "dashboard-empty-mobile");
  const partial = await open(375, "error");
  await partial.getByText("Saved listings are temporarily unavailable.").waitFor();
  assert.equal(await partial.getByRole("link", { name: /Dev Patel/ }).count(), 1);
  await inspect(partial, "dashboard-partial-error");
  await partial.route("**/properties/saved", route => route.fulfill({ json: { data: [], page: { page: 1, page_size: 3, total: 0 } } }));
  await partial.getByText("Activity is temporarily unavailable.").waitFor(); // the analytics section fails on its own, as the saved section does
  await partial.locator("#saved").getByRole("button", { name: "Try again", exact: true }).click();
  await partial.getByText("No saved places yet", { exact: true }).waitFor();
  const reviewFailure = await open(375, "review-error");
  const reviewSection = reviewFailure.getByRole("region", { name: "Reviews", exact: true });
  await reviewSection.getByText("Reviews are temporarily unavailable.", { exact: true }).first().waitFor();
  assert.equal(await reviewFailure.getByRole("link", { name: /Dev Patel/ }).count(), 1);
  await inspect(reviewFailure, "dashboard-review-error-mobile");
  const bookingsBeforeRetry = requests.filter(request => request.path === "bookings/byGuest").length;
  await reviewFailure.route("**/reviews/byProperty", route => route.fulfill({ json: { data: reviews, page: { page: 1, page_size: 50, total: reviews.length } } }));
  await reviewSection.getByRole("button", { name: "Try again", exact: true }).first().click();
  await reviewSection.getByText(review.review_text, { exact: true }).waitFor();
  assert.equal(requests.filter(request => request.path === "bookings/byGuest").length, bookingsBeforeRetry, "retry reloads only the failed review");
  const before = requests.length;
  await open(375, "empty", "host");
  assert.equal(requests.length, before, "host cannot fetch guest dashboard data");
  assert.deepEqual(errors, [], "runtime errors");
  console.log("ok keyboard section links, independent pagination, persisted reviews/replies, local retry, host guard and zero runtime errors");
} finally { await browser.close(); }
