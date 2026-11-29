/** Controlled review UI fixtures only. Real persistence/event delivery is verified separately. */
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
const listing = { property_id: "place-1", host_id: "host-1", title: "Garden apartment near downtown", description: "A quiet city stay", property_type: "APARTMENT", city: "San Jose", state: "CA", country: "US", capacity: 4, bedrooms: 2, bathrooms: 1, nightly_price: 100, cleaning_fee: 25, rating: 5, review_count: 1, amenities: [], images: [], status: "ACTIVE", instant_book: false };
const stay = { reservation_id: "stay-1", property_id: "place-1", guest_id: "guest-1", check_in: "2025-06-01", check_out: "2025-06-04", guest_count: 2, status: "CONFIRMED", price_breakdown: {}, history: [] };
const review = { review_id: "review-1", reservation_id: "stay-1", property_id: "place-1", guest_id: "guest-1", host_id: "host-1", rating: 5, review_text: "A peaceful stay, with space to relax after exploring the city.\nWe enjoyed the quiet garden.", created_datetime: "2025-06-05T10:00:00Z", response_text: null, response_datetime: null };
const envelope = data => ({ data });
async function open(width, role, path, state = { rows: [] }) {
  const context = await browser.newContext({ viewport: { width, height: 900 }, reducedMotion: "reduce" });
  if (role) await context.addInitScript(role => sessionStorage.setItem("airbnb-prototype.session", JSON.stringify({ token: "controlled-test-token", expiresAt: Date.now() + 3600000, user: { id: role === "nonowner" ? "host-2" : `${role}-1`, role: role === "nonowner" ? "host" : role } })), role);
  const page = await context.newPage();
  page.on("pageerror", error => errors.push(error.message));
  await page.routeWebSocket("**/ws*", () => {});
  await page.route("**/analytics/**", route => route.fulfill({ status: 503, json: { error: { code: "UNAVAILABLE", message: "Analytics are unavailable in this review fixture." } } }));
  await page.route("**/properties/facets", route => route.fulfill({ json: envelope({ cities: [], amenities: [], property_types: [] }) }));
  await page.route("**/properties/get", route => route.fulfill({ json: envelope(listing) }));
  await page.route("**/hosts/get", route => route.fulfill({ json: envelope({ name: "Morgan Host", profile_photo_url: null, verification_status: "VERIFIED", host_since: "2020-01-01", response_rate: 0.9, response_time: 60 }) }));
  await page.route("**/properties/availability", route => route.fulfill({ json: envelope({ availability_version: 1, is_available: true, conflicting_nights: [] }) }));
  await page.route("**/properties/search", route => route.fulfill({ json: envelope([listing]) }));
  await page.route("**/properties/saved", route => route.fulfill({ json: envelope([]) }));
  await page.route("**/threads/byUser", route => route.fulfill({ json: envelope([]) }));
  await page.route("**/bookings/get", route => route.fulfill({ json: envelope(stay) }));
  await page.route("**/bookings/byProperty", route => route.fulfill({ json: envelope([]) }));
  await page.route("**/bookings/byGuest", route => route.fulfill({ json: envelope(route.request().postDataJSON().upcoming ? [] : [{ ...stay, review_prompt: !state.rows.some(row => row.reservation_id === stay.reservation_id) }]) }));
  await page.route(/\/reviews\/(create|get|byProperty|respond)$/, async route => {
    const endpoint = new URL(route.request().url()).pathname;
    const body = route.request().postDataJSON();
    if (endpoint === "/reviews/byProperty") {
      if (state.readError) return route.fulfill({ status: 503, json: { error: { code: "UNAVAILABLE", message: "Reviews are temporarily unavailable.", trace_id: "controlled-review-error" } } });
      const size = body.page_size ?? 5;
      const rows = state.rows.slice((body.page - 1) * size, body.page * size);
      return route.fulfill({ json: { data: rows, page: { page: body.page, page_size: size, total: state.rows.length }, summary: { count: state.rows.length, average: state.rows.length ? state.rows.reduce((sum, row) => sum + row.rating, 0) / state.rows.length : 0 } } });
    }
    if (endpoint === "/reviews/create") {
      state.creates = (state.creates ?? 0) + 1;
      if (state.failCreate && state.creates === 1) return route.fulfill({ status: 503, json: { error: { code: "UNAVAILABLE", message: "Please retry publishing your review." } } });
      state.rows = [{ ...review, rating: body.rating, review_text: body.review_text }];
      if (state.duplicateCreate) return route.fulfill({ status: 409, json: { error: { code: "ALREADY_REVIEWED", message: "Already reviewed" } } });
      return route.fulfill({ status: 201, json: envelope(state.rows[0]) });
    }
    if (endpoint === "/reviews/respond") {
      state.replies = (state.replies ?? 0) + 1;
      if (state.failReply && state.replies === 1) return route.fulfill({ status: 503, json: { error: { code: "UNAVAILABLE", message: "Please retry publishing your reply." } } });
      state.rows = state.rows.map(row => row.review_id === body.review_id ? { ...row, response_text: body.response_text, response_datetime: "2025-06-06T10:00:00Z" } : row);
      if (state.duplicateReply) return route.fulfill({ status: 409, json: { error: { code: "ALREADY_RESPONDED", message: "Already replied" } } });
      return route.fulfill({ json: envelope(state.rows.find(row => row.review_id === body.review_id)) });
    }
    if (endpoint === "/reviews/get") return route.fulfill({ json: envelope(state.rows.find(row => row.review_id === body.review_id)) });
    return route.fulfill({ status: 404, json: { error: { message: "Unknown controlled test route" } } });
  });
  await page.goto(`${base}${path}`);
  return page;
}

async function inspect(page, name) {
  await page.evaluate(async () => { await document.fonts.ready; scrollTo({ top: 0, behavior: "instant" }); });
  assert.equal(await page.evaluate(() => document.documentElement.scrollWidth > innerWidth), false, `${name}: overflow`);
  const detailReviews = page.locator('section[aria-labelledby="property-reviews"]');
  const controls = await detailReviews.count() ? detailReviews : page.locator("main");
  for (const control of await controls.locator("button, select, textarea").all()) {
    if (!(await control.isVisible())) continue;
    const box = await control.boundingBox();
    assert.ok(box && box.width >= 44 && box.height >= 44, `${name}: touch target ${await control.getAttribute("aria-label") ?? await control.innerText()} ${JSON.stringify(box)}`);
  }
  await page.addScriptTag({ path: require.resolve("axe-core/axe.min.js") });
  const violations = await page.evaluate(async () => (await window.axe.run(document.querySelector("main"))).violations);
  assert.deepEqual(violations.map(v => ({ id: v.id, nodes: v.nodes.map(n => n.target) })), [], `${name}: accessibility`);
  if (evidence) await page.screenshot({ path: join(evidence, `${name}.png`), fullPage: true });
  console.log(`ok ${name}: controlled test data; no overflow or accessibility violations`);
}

try {
  for (const [width, label] of [[1280, "desktop"], [375, "mobile"]]) {
    const state = { rows: [], failCreate: true };
    const guest = await open(width, "guest", "/dashboard", state);
    const history = guest.getByRole("region", { name: "History", exact: true });
    await history.getByRole("link", { name: "Review your stay" }).focus();
    await guest.keyboard.press("Enter");
    const rating = guest.getByLabel("Rating", { exact: true });
    await rating.waitFor();
    assert.equal(new URL(guest.url()).hash, "#review");
    assert.equal(await guest.getByRole("heading", { name: "Your review", exact: true }).evaluate(node => node === document.activeElement), true);
    await inspect(guest, `reviews-form-${label}`);
    await guest.getByRole("button", { name: "Publish review" }).click();
    assert.equal(await rating.getAttribute("aria-invalid"), "true");
    assert.equal(await rating.evaluate(node => document.getElementById(node.getAttribute("aria-describedby"))?.textContent), "Choose a rating from 1 to 5.");
    await inspect(guest, `reviews-rating-validation-${label}`);
    await rating.focus(); await guest.keyboard.press("5"); await guest.keyboard.press("Tab");
    assert.equal(await rating.inputValue(), "5");
    const text = guest.getByRole("textbox", { name: "Your review", exact: true });
    assert.equal(await text.evaluate(node => node === document.activeElement), true);
    assert.equal(await text.getAttribute("maxlength"), "4000");
    await guest.getByRole("button", { name: "Publish review" }).click();
    assert.equal(await text.getAttribute("aria-invalid"), "true");
    assert.match(await text.evaluate(node => node.getAttribute("aria-describedby").split(" ").map(id => document.getElementById(id)?.textContent).join(" ")), /Your review will be public.*4,000 characters.*Write your review before publishing/);
    await inspect(guest, `reviews-text-validation-${label}`);
    await text.fill(review.review_text);
    await guest.getByRole("button", { name: "Publish review" }).focus(); await guest.keyboard.press("Enter");
    await guest.getByText("Please retry publishing your review.", { exact: true }).waitFor();
    assert.equal(await text.inputValue(), review.review_text);
    await inspect(guest, `reviews-failed-input-${label}`);
    await guest.getByRole("button", { name: "Publish review" }).click();
    await guest.getByText("Your review is published.", { exact: true }).waitFor();
    assert.equal(state.creates, 2);
    await guest.reload(); await guest.getByText(review.review_text, { exact: true }).waitFor();
    assert.equal(await guest.getByRole("textbox", { name: "Your review" }).count(), 0);
    await inspect(guest, `reviews-saved-${label}`);
    await guest.getByRole("link", { name: "Read all guest reviews" }).click();
    await guest.getByText("5.00 out of 5 · 1 review", { exact: true }).waitFor();
    await inspect(guest, `reviews-public-${label}`);
    await guest.context().close();

    state.failReply = true;
    const host = await open(width, "host", "/host", state);
    await host.getByRole("button", { name: `Manage listing: ${listing.title}`, exact: true }).click();
    await host.getByRole("button", { name: "Reviews", exact: true }).focus(); await host.keyboard.press("Enter");
    const reply = host.getByLabel("Your reply", { exact: true });
    await reply.waitFor();
    assert.equal(await reply.getAttribute("maxlength"), "2000");
    await host.getByRole("button", { name: "Publish reply" }).click();
    assert.equal(await reply.getAttribute("aria-invalid"), "true");
    await inspect(host, `reviews-reply-validation-${label}`);
    await reply.fill("Thank you for staying. We hope to welcome you back.");
    await inspect(host, `reviews-host-form-${label}`);
    await host.getByRole("button", { name: "Publish reply" }).click();
    await host.getByText("Please retry publishing your reply.", { exact: true }).waitFor();
    assert.equal(await reply.inputValue(), "Thank you for staying. We hope to welcome you back.");
    await host.getByRole("button", { name: "Publish reply" }).click();
    await host.getByText("Your reply is published.", { exact: true }).waitFor();
    await inspect(host, `reviews-host-replied-${label}`);
    await host.context().close();

    const visitor = await open(width, null, "/property/place-1", state);
    await visitor.getByText("Thank you for staying. We hope to welcome you back.", { exact: true }).waitFor();
    assert.equal(await visitor.getByLabel("Your reply", { exact: true }).count(), 0);
    await inspect(visitor, `reviews-property-detail-${label}`);
    await visitor.context().close();
  }

  const pages = { rows: Array.from({ length: 6 }, (_, i) => ({ ...review, review_id: `review-${i}`, reservation_id: `stay-${i}`, review_text: i === 5 ? "Last review page." : `Guest experience ${i + 1}. ${"Longword".repeat(80)}` })) };
  const paged = await open(375, null, "/property/place-1", pages);
  await paged.getByText(/Guest experience 1/).waitFor();
  await inspect(paged, "reviews-pagination-mobile");
  await paged.getByRole("button", { name: "Next", exact: true }).focus(); await paged.keyboard.press("Enter");
  await paged.getByText("Last review page.", { exact: true }).waitFor();
  assert.equal(await paged.getByRole("button", { name: "Next", exact: true }).isDisabled(), true);
  await inspect(paged, "reviews-last-page-mobile");
  await paged.context().close();

  const unavailable = { rows: [], readError: true };
  const failed = await open(375, null, "/property/place-1", unavailable);
  await failed.getByText("Reviews are temporarily unavailable.", { exact: true }).waitFor();
  assert.equal(await failed.getByText("No reviews yet", { exact: true }).count(), 0);
  await inspect(failed, "reviews-error-mobile");
  unavailable.readError = false;
  await failed.getByRole("button", { name: "Try again", exact: true }).click();
  await failed.getByText("No reviews yet", { exact: true }).waitFor();
  await inspect(failed, "reviews-empty-mobile");
  await failed.context().close();

  const duplicate = { rows: [], duplicateCreate: true, duplicateReply: true };
  const retryGuest = await open(375, "guest", "/trips/stay-1", duplicate);
  await retryGuest.getByLabel("Rating", { exact: true }).selectOption("5");
  await retryGuest.getByRole("textbox", { name: "Your review", exact: true }).fill(review.review_text);
  await retryGuest.getByRole("button", { name: "Publish review" }).click();
  await retryGuest.getByText("Your review is published.", { exact: true }).waitFor();
  await retryGuest.context().close();
  const retryHost = await open(375, "host", "/property/place-1/reviews", duplicate);
  await retryHost.getByLabel("Your reply", { exact: true }).fill("The persisted host reply.");
  await retryHost.getByRole("button", { name: "Publish reply" }).click();
  await retryHost.getByText("The persisted host reply.", { exact: true }).waitFor();
  await retryHost.context().close();
  const nonowner = await open(375, "nonowner", "/property/place-1/reviews", { rows: [review] });
  await nonowner.getByText(review.review_text, { exact: true }).waitFor();
  assert.equal(await nonowner.getByLabel("Your reply", { exact: true }).count(), 0);
  await nonowner.context().close();
  const book = await open(375, "guest", "/book/place-1", { rows: [] });
  await book.getByRole("link", { name: "Read guest reviews", exact: true }).click();
  await book.getByText("No reviews yet", { exact: true }).waitFor();
  await book.context().close();
  assert.deepEqual(errors, [], "browser runtime errors");
  console.log("ok review entry points, persisted create/reply, failure retention, duplicate recovery, paging, keyboard and owner guards; controlled fixtures only");
} finally { await browser.close(); }
