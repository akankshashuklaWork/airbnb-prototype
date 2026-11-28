/** US-23 two-browser test against the REAL stack (REQ-RT-01): no API responses are mocked.
 *
 * Needs `make up && make topics && make services-up` (user, property and booking services, the booking-worker, BOTH outbox
 * relays and the realtime gateway on :8008, whose ALLOWED_ORIGINS must contain the page's origin: the default is
 * http://localhost:5173 and http://127.0.0.1:5173) and Vite on that port. From the frontend folder:
 *
 *   BASE_URL=http://127.0.0.1:5173 EVIDENCE_DIR=<empty folder> node e2e/live.e2e.mjs
 *
 * It creates its own host, guests and listings (names unique per run). Four things are measured ROUNDS times each:
 *   1. a guest's open booking page warns when another guest takes the same nights;
 *   2. a guest's open status page turns "confirmed" when the host approves;
 *   3. the host's open reservation list shows a new request;
 *   4. the host's open calendar marks the nights reserved.
 * Each time the page must change without a reload (a marker set on `window` must survive) and within 2 seconds.
 */
import assert from "node:assert/strict";
import { mkdir, writeFile } from "node:fs/promises";
import { chromium } from "playwright-core";

const base = process.env.BASE_URL ?? "http://127.0.0.1:5173";
assert.ok(["localhost", "127.0.0.1"].includes(new URL(base).hostname), "This fixture-creating test is local only");
const out = process.env.EVIDENCE_DIR;
assert.ok(out, "Set EVIDENCE_DIR to an empty folder for the screenshots and results");
await mkdir(out, { recursive: true });
const ROUNDS = Number(process.env.ROUNDS ?? 10);
const LIMIT_MS = 2000;
const run = crypto.randomUUID().slice(0, 8);

async function api(path, body, token, { status = 200, key } = {}) {
  const response = await fetch(base + path, {
    method: "POST",
    headers: { "Content-Type": "application/json", ...(token ? { Authorization: `Bearer ${token}` } : {}), ...(key ? { "Idempotency-Key": key } : {}) },
    body: JSON.stringify(body),
  });
  const json = await response.json();
  assert.equal(response.status, status, `${path}: expected ${status}, received ${response.status} ${JSON.stringify(json.error ?? {})}`);
  return json.data;
}
const sleep = ms => new Promise(resolve => setTimeout(resolve, ms));
const pct = (values, p) => values.slice().sort((a, b) => a - b)[Math.max(0, Math.ceil(values.length * p) - 1)];
const summary = values => ({ n: values.length, p50: pct(values, 0.5), p95: pct(values, 0.95), max: Math.max(...values) });

// ---- people and listings (all through the real API)
const password = `Live-${crypto.randomUUID()}`;
async function person(role, profile) {
  const email = `${role}.${run}.${crypto.randomUUID().slice(0, 4)}@example.test`;
  await api(`/${role}s/create`, { ...profile, email, password }, undefined, { status: 201 });
  const login = await api("/auth/login", { email, password, role });
  return { token: login.token, id: login.user.id, session: { token: login.token, expiresAt: Date.now() + login.expires_in * 1000, user: login.user } };
}
const host = await person("host", { name: `Live Host ${run}` });
const watcher = await person("host", { name: `Live Watcher ${run}` }); // owns only the two listings the host console watches (it lists 6 a page)
const guestA = await person("guest", { first_name: "Alma", last_name: `Live${run}` });
const guestB = await person("guest", { first_name: "Boris", last_name: `Live${run}` });
const guestC = await person("guest", { first_name: "Cleo", last_name: `Live${run}` });
const listing = (title, instant, owner = host) => api("/properties/create", {
  title, description: "Created by the US-23 live test.", property_type: "APARTMENT", address_line: "23 Live Lane", city: "San Jose", state: "CA",
  capacity: 4, bedrooms: 1, bathrooms: 1, nightly_price: 120, cleaning_fee: 20, instant_book: instant,
}, owner.token, { status: 201 });
const day = offset => new Date(Date.now() + offset * 86400000).toISOString().slice(0, 10);
const request = (guest, propertyId, checkIn, checkOut) => api("/bookings/request", {
  property_id: propertyId, check_in: checkIn, check_out: checkOut, guest_count: 2,
}, guest.token, { status: 202, key: `live-${crypto.randomUUID()}` });
async function until(check, what, timeout = 30000) {
  const started = Date.now();
  while (Date.now() - started < timeout) { const value = await check(); if (value) return value; await sleep(100); }
  throw new Error(`timed out waiting for ${what}`);
}

// ---- browsers
const browser = await chromium.launch({
  executablePath: process.env.CHROME_PATH ?? "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome", headless: true,
});
const frames = []; // every push a browser received: how long after the event itself it arrived
async function open(who, path) {
  const context = await browser.newContext({ viewport: { width: 1280, height: 900 } });
  await context.addInitScript(session => sessionStorage.setItem("airbnb-prototype.session", JSON.stringify(session)), who.session);
  const page = await context.newPage();
  const subscribed = [];
  page.on("websocket", socket => {
    socket.on("framesent", frame => { try { subscribed.push(JSON.parse(String(frame.payload))); } catch { /* ignore */ } });
    socket.on("framereceived", frame => {
      const received = Date.now();
      try { const push = JSON.parse(String(frame.payload)); if (push.event_ts) frames.push({ type: push.type, ms: received - Date.parse(push.event_ts) }); } catch { /* ignore */ }
    });
  });
  await page.goto(base + path);
  await page.evaluate(() => { window.__noReload = "still the same page"; });
  page.subscribed = channel => subscribed.some(frame => frame.action === "subscribe" && frame.channel === channel);
  page.samePage = async () => (await page.evaluate(() => window.__noReload)) === "still the same page";
  return page;
}
const results = { rounds: ROUNDS, limit_ms: LIMIT_MS, started_at: new Date().toISOString() };
const checks = [];
function record(name, samples, extra = {}) {
  const stats = summary(samples);
  results[name] = { ...stats, samples, ...extra };
  assert.ok(stats.p95 <= LIMIT_MS, `${name}: p95 ${stats.p95} ms is over ${LIMIT_MS} ms`);
  checks.push(name);
  console.log(`ok: ${name}: ${stats.n} rounds, p50=${stats.p50} ms, p95=${stats.p95} ms, max=${stats.max} ms`);
}

try {
  // 1. a booking page open for nights that another guest takes
  const warned = [];
  for (let round = 0; round < ROUNDS; round++) {
    const place = await listing(`Live instant ${run}-${round}`, true);
    const checkIn = day(40 + round), checkOut = day(43 + round);
    const page = await open(guestA, `/book/${place.property_id}?check_in=${checkIn}&check_out=${checkOut}&guests=2`);
    await page.getByRole("heading", { name: "Review your trip" }).waitFor();
    await until(() => page.subscribed(`property:${place.property_id}`), "the page to subscribe to the property's channel");
    const sent = Date.now();
    await request(guestB, place.property_id, checkIn, checkOut); // instant-book: the worker confirms and reserves the nights
    await page.getByRole("alert").filter({ hasText: "Some of these nights were just taken" }).waitFor({ timeout: 10000 });
    warned.push(Date.now() - sent);
    assert.ok(await page.samePage(), "the booking page reloaded");
    if (round === 0) await page.screenshot({ path: `${out}/live-booking-page-warning.png` });
    if (round === 0) { // the guest asks anyway: the REAL worker rejects it, and the status page says so without a refresh
      await page.getByRole("button", { name: "Continue" }).click();
      await page.getByRole("button", { name: "Continue" }).click();
      await page.getByRole("button", { name: "Request to book" }).click();
      await page.getByText("These dates just got booked").waitFor({ timeout: 15000 });
      await page.screenshot({ path: `${out}/live-status-rejected.png` });
    }
    await page.context().close();
  }
  record("1 booking page warns when another guest takes the nights (request sent to warning visible)", warned);

  // 2. a status page open while the host approves
  const approved = [];
  const normal = await listing(`Live normal ${run}`, false);
  for (let round = 0; round < ROUNDS; round++) {
    const { reservation_id: id } = await request(guestC, normal.property_id, day(100 + round * 5), day(103 + round * 5));
    const pending = await until(async () => {
      const data = await api("/bookings/get", { reservation_id: id }, guestC.token).catch(() => null);
      return data?.status === "PENDING" ? data : null;
    }, "the worker to save the request");
    const page = await open(guestC, `/trips/${id}`);
    await page.getByText("Waiting for your host").waitFor();
    await until(() => page.subscribed(`user:${guestC.id}`), "the page to subscribe to the guest's channel");
    await api("/bookings/approve", { reservation_id: id, expected_row_version: pending.row_version }, host.token, { key: `live-${crypto.randomUUID()}` });
    const sent = Date.now();
    await page.getByText("Your stay is confirmed").waitFor({ timeout: 10000 });
    approved.push(Date.now() - sent);
    assert.ok(await page.samePage(), "the status page reloaded");
    if (round === 0) await page.screenshot({ path: `${out}/live-status-confirmed.png` });
    await page.context().close();
  }
  record("2 status page turns confirmed when the host approves (approve returned to page updated)", approved);

  // 3. the host's reservation list while a guest asks
  const listed = [];
  // its own listing: the list shows 10 reservations a page, and scenario 2 left 10 on the other one
  const queue = await listing(`Live queue ${run}`, false, watcher);
  const calendar = await listing(`Live calendar ${run}`, true, watcher); // both exist before the host page loads its list
  const hostPage = await open(watcher, "/host");
  await hostPage.getByRole("button", { name: `Manage ${queue.title}` }).click();
  await hostPage.getByRole("heading", { name: "Reservations" }).waitFor();
  await until(() => hostPage.subscribed(`property:${queue.property_id}`), "the host's page to subscribe");
  for (let round = 0; round < ROUNDS; round++) {
    const sent = Date.now();
    const { reservation_id: id } = await request(guestA, queue.property_id, day(200 + round * 5), day(203 + round * 5));
    await hostPage.getByText(`Reservation ${id}`).waitFor({ timeout: 10000 });
    listed.push(Date.now() - sent);
    if (round === 0) await hostPage.screenshot({ path: `${out}/live-host-list.png` });
  }
  assert.ok(await hostPage.samePage(), "the host console reloaded");
  record("3 host's list shows a new request (request sent to row visible, includes the worker)", listed);

  // 4. the host's calendar while nights are reserved
  const marked = [];
  const next = new Date(); next.setUTCMonth(next.getUTCMonth() + 1, 1);
  const first = next.toISOString().slice(0, 8);
  await hostPage.getByRole("button", { name: "All listings" }).click();
  await hostPage.getByRole("button", { name: `Manage ${calendar.title}` }).click();
  await hostPage.getByRole("button", { name: "Calendar" }).click();
  await hostPage.getByRole("button", { name: "Next month" }).click();
  await until(() => hostPage.subscribed(`property:${calendar.property_id}`), "the calendar to subscribe");
  const cell = (n, state) => hostPage.getByRole("button", { name: new RegExp(`^${new Date(`${first}${String(n).padStart(2, "0")}T00:00:00Z`)
    .toLocaleDateString("en-US", { month: "long", day: "numeric", year: "numeric", timeZone: "UTC" })}.*${state}`) });
  for (let round = 0; round < Math.min(ROUNDS, 8); round++) {
    const startDay = 2 + round * 3;
    const sent = Date.now();
    await request(guestB, calendar.property_id, `${first}${String(startDay).padStart(2, "0")}`, `${first}${String(startDay + 2).padStart(2, "0")}`);
    await cell(startDay, "Reserved").waitFor({ timeout: 10000 });
    marked.push(Date.now() - sent);
    if (round === 0) await hostPage.screenshot({ path: `${out}/live-host-calendar.png` });
  }
  assert.ok(await hostPage.samePage(), "the calendar reloaded");
  record("4 host's calendar marks the nights reserved (request sent to night marked, includes the worker)", marked);

  // the pushes themselves, measured from the event's own timestamp to the moment the browser received the frame
  for (const type of ["booking.status", "availability.changed"]) {
    const samples = frames.filter(frame => frame.type === type).map(frame => frame.ms);
    assert.ok(samples.length >= ROUNDS, `expected at least ${ROUNDS} ${type} frames, saw ${samples.length}`);
    results[`push ${type}`] = summary(samples);
    assert.ok(results[`push ${type}`].p95 <= LIMIT_MS, `${type} frames arrive too slowly`);
    console.log(`ok: ${type} pushes: ${samples.length} frames, event to browser p50=${results[`push ${type}`].p50} ms, p95=${results[`push ${type}`].p95} ms, max=${results[`push ${type}`].max} ms`);
  }
} finally {
  await browser.close();
  results.checks = checks;
  results.finished_at = new Date().toISOString();
  await writeFile(`${out}/live-latency.json`, JSON.stringify(results, null, 2));
}
console.log(`${checks.length} live checks passed`);
