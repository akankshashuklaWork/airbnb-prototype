/** US-47 integration test. Requires the local user/property/booking services, Kafka worker and frontend.
 * Creates isolated demo accounts/listings in the local development databases. No API responses are mocked.
 * Optional screenshots/results: E2E_OUTPUT_DIR must be an absolute directory outside the repository.
 */
import assert from "node:assert/strict";
import { randomBytes, randomUUID } from "node:crypto";
import { mkdir, writeFile } from "node:fs/promises";
import { createRequire } from "node:module";
import { resolve, isAbsolute, relative } from "node:path";
import { fileURLToPath } from "node:url";
import { chromium } from "playwright-core";
const require = createRequire(import.meta.url);
const base = process.env.BASE_URL ?? "http://127.0.0.1:5173";
assert.ok(["localhost", "127.0.0.1"].includes(new URL(base).hostname), "Use an isolated local development server");
const output = process.env.E2E_OUTPUT_DIR;
if (output) {
  const repo = fileURLToPath(new URL("../../", import.meta.url));
  assert.ok(isAbsolute(output) && relative(repo, resolve(output)).startsWith(".."), "Evidence must be outside the repository");
  await mkdir(output, { recursive: true });
}
const checks = [];
const check = (name, condition = true) => { assert.ok(condition, name); checks.push(name); console.log(`PASS ${name}`); };
async function api(path, body, token, key, expected = 200) {
  const response = await fetch(base + path, { method: "POST", headers: { "Content-Type": "application/json", ...(token ? { Authorization: `Bearer ${token}` } : {}), ...(key ? { "Idempotency-Key": key } : {}) }, body: JSON.stringify(body), signal: AbortSignal.timeout(20000) });
  const result = await response.json();
  assert.equal(response.status, expected, `${path}: ${JSON.stringify(result.error ?? {})}`);
  return result.data;
}
const suffix = randomUUID().slice(0, 8);
const password = `Us47-${randomBytes(12).toString("hex")}`;
const hostEmail = `us47-host-${suffix}@example.test`;
const guestEmail = `us47-guest-${suffix}@example.test`;
await api("/hosts/create", { name: "US47 Demo Host", email: hostEmail, password }, null, null, 201);
await api("/guests/create", { first_name: "US47", last_name: "Demo Guest", email: guestEmail, password }, null, null, 201);
const host = await api("/auth/login", { email: hostEmail, password, role: "host" });
const guest = await api("/auth/login", { email: guestEmail, password, role: "guest" });
const listings = [];
for (const [title, price, type] of [["Garden studio", 125, "APARTMENT"], ["Downtown loft", 180, "LOFT"], ["Willow cottage", 220, "HOUSE"]]) {
  listings.push(await api("/properties/create", { title, description: "A local US-47 integration test listing.", property_type: type, address_line: "47 Demo Lane", city: "San Jose", state: "CA", country: "US", capacity: 4, bedrooms: 2, bathrooms: 1, nightly_price: price, cleaning_fee: 35, amenities: ["wifi", "kitchen"], images: [], status: "ACTIVE" }, host.token, null, 201));
}
const propertyId = listings[0].property_id;
const now = new Date();
const next = new Date(Date.UTC(now.getUTCFullYear(), now.getUTCMonth() + 1, 1)).toISOString().slice(0, 7);
const day = n => `${next}-${String(n).padStart(2, "0")}`;
const long = n => new Date(`${day(n)}T00:00:00Z`).toLocaleDateString("en-US", { month: "long", day: "numeric", year: "numeric", timeZone: "UTC" });
const reservations = [];
for (const start of [10, 16, 21]) {
  const receipt = await api("/bookings/request", { property_id: propertyId, check_in: day(start), check_out: day(start + 2), guest_count: 2, guest_message: "We look forward to visiting San Jose." }, guest.token, randomUUID(), 202);
  let pending;
  for (let attempt = 0; attempt < 30; attempt++) {
    const items = await api("/bookings/byProperty", { property_id: propertyId }, host.token);
    pending = items.find(r => r.reservation_id === receipt.reservation_id);
    if (pending) break;
    await new Promise(r => setTimeout(r, 1000));
  }
  assert.equal(pending?.status, "PENDING", "Kafka worker must persist the request");
  reservations.push(pending);
}
const browser = await chromium.launch({ executablePath: process.env.CHROME_PATH ?? "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome", headless: true });
try {
  const page = await browser.newPage({ viewport: { width: 1440, height: 1000 }, reducedMotion: "reduce" });
  page.setDefaultTimeout(15000);
  const row = index => page.getByRole("listitem").filter({ hasText: `Reservation ${reservations[index].reservation_id}` });
  const availability = () => api("/properties/availability", { action: "QUERY", property_id: propertyId, start_date: day(1), end_date: day(28) });
  const snapshot = async name => {
    await page.evaluate(async () => { scrollTo(0, 0); await document.fonts.ready; });
    assert.equal(await page.evaluate(() => document.documentElement.scrollWidth > innerWidth), false, `${name}: horizontal overflow`);
    await page.addScriptTag({ path: require.resolve("axe-core/axe.min.js") });
    const violations = await page.evaluate(async () => (await window.axe.run(document.querySelector("main"), { runOnly: { type: "tag", values: ["wcag2a", "wcag2aa", "wcag21aa"] } })).violations.map(v => ({ id: v.id, nodes: v.nodes.map(n => n.target) })));
    assert.deepEqual(violations, [], `${name}: axe violations`);
    if (output) await page.screenshot({ path: `${output}/${name}.png`, fullPage: true });
    check(`${name}: no overflow or accessibility violations`);
  };
  await page.goto(`${base}/host`);
  await page.getByLabel("Host", { exact: true }).check();
  await page.getByLabel("Email", { exact: true }).fill(hostEmail);
  await page.getByLabel("Password", { exact: true }).fill(password);
  await page.getByRole("button", { name: "Log in", exact: true }).click();
  await page.getByRole("button", { name: "Manage listing: Garden studio" }).waitFor();
  check("Host login returns to own three listings", await page.getByRole("article").count() === 3);
  await snapshot("desktop-listings");
  await page.getByRole("button", { name: "Manage listing: Garden studio" }).click();
  await row(0).waitFor();
  await snapshot("desktop-reservations");
  await row(0).getByRole("button", { name: "Approve request" }).click();
  await page.getByRole("button", { name: "Confirm approval" }).click();
  await row(0).getByText("Approved", { exact: true }).waitFor();
  check("Approval persists and reserves nights", (await availability()).reserved.some(i => i.start_date === day(10) && i.end_date === day(12)));
  await row(1).getByRole("button", { name: "Decline request" }).click();
  await page.getByRole("button", { name: "Confirm decline" }).click();
  await row(1).getByText("Declined", { exact: true }).waitFor();
  check("Decline persists", (await api("/bookings/get", { reservation_id: reservations[1].reservation_id }, host.token)).status === "DECLINED");
  await api("/properties/availability", { action: "BLOCK", property_id: propertyId, start_date: day(21), end_date: day(23) }, host.token, null, 201);
  await row(2).getByRole("button", { name: "Approve request" }).click();
  await page.getByRole("button", { name: "Confirm approval" }).click();
  await page.getByText("Dates no longer available", { exact: true }).waitFor();
  await row(2).getByText("Declined", { exact: true }).waitFor();
  check("Real approval conflict shows toast and refreshes declined request");
  await page.getByRole("button", { name: "Calendar", exact: true }).click();
  await page.getByRole("button", { name: "Next month" }).click();
  await page.getByRole("button", { name: `${long(10)}, Reserved`, exact: true }).waitFor();
  const from = await page.getByRole("button", { name: `${long(2)}, Available`, exact: true }).boundingBox();
  const to = await page.getByRole("button", { name: `${long(4)}, Available`, exact: true }).boundingBox();
  await page.mouse.move(from.x + from.width / 2, from.y + from.height / 2);
  await page.mouse.down();
  await page.mouse.move(to.x + to.width / 2, to.y + to.height / 2, { steps: 12 });
  await page.mouse.up();
  assert.equal(await page.getByLabel("First night").inputValue(), day(2));
  assert.equal(await page.getByLabel("Last night").inputValue(), day(4));
  await page.getByRole("button", { name: "Block nights", exact: true }).click();
  await page.getByText("Nights blocked", { exact: true }).waitFor();
  check("Mouse drag blocks three nights with exclusive API end", (await availability()).blocked.some(i => i.start_date === day(2) && i.end_date === day(5)));
  await page.getByRole("button", { name: new RegExp(`^Unblock .* 2,`) }).click();
  await page.getByText("Nights unblocked", { exact: true }).waitFor();
  check("Unblocking removes only the chosen interval", !(await availability()).blocked.some(i => i.start_date === day(2)));
  await page.getByRole("button", { name: `${long(6)}, Available`, exact: true }).focus(); await page.keyboard.press("Enter");
  await page.getByRole("button", { name: `${long(7)}, Available`, exact: true }).focus(); await page.keyboard.press("Enter");
  await page.getByRole("button", { name: "Block nights", exact: true }).click();
  await page.getByRole("button", { name: `${long(6)}, Blocked`, exact: true }).waitFor();
  check("Keyboard selection saves the same calendar interval", (await availability()).blocked.some(i => i.start_date === day(6) && i.end_date === day(8)));
  await page.getByRole("button", { name: "Dismiss", exact: true }).click();
  await snapshot("desktop-calendar");
  await page.setViewportSize({ width: 390, height: 844 });
  await snapshot("mobile-calendar");
  await page.getByRole("button", { name: "Reservations", exact: true }).click();
  await row(0).getByText("Approved", { exact: true }).waitFor();
  await snapshot("mobile-reservations");
  await row(0).getByRole("button", { name: "Cancel reservation" }).click();
  check("Host cancellation requires a reason", await page.getByRole("button", { name: "Confirm cancellation" }).isDisabled());
  const cancellationAttempts = [];
  page.on("request", request => {
    if (request.url().endsWith("/bookings/cancel")) cancellationAttempts.push({ body: request.postDataJSON(), key: request.headers()["idempotency-key"] });
  });
  let dropped = false;
  await page.route("**/bookings/cancel", async route => {
    if (dropped) return route.continue();
    dropped = true;
    const response = await route.fetch();
    assert.equal(response.status(), 200);
    await route.abort("failed"); // The real cancellation committed; lose only its response.
  });
  await page.getByLabel("Cancellation reason").fill("Emergency maintenance");
  await page.getByRole("button", { name: "Confirm cancellation" }).click();
  await page.getByRole("button", { name: "Check cancellation result" }).waitFor();
  await page.reload();
  await page.getByRole("button", { name: "Manage listing: Garden studio" }).click();
  await row(0).getByText("Cancelled", { exact: true }).waitFor();
  await page.getByRole("button", { name: "Check cancellation result" }).waitFor();
  await snapshot("mobile-recovery");
  await page.setViewportSize({ width: 1440, height: 1000 });
  await snapshot("desktop-recovery");
  await page.getByRole("button", { name: "Check cancellation result" }).click();
  await page.getByText("Reservation cancelled", { exact: true }).waitFor();
  assert.equal(cancellationAttempts.length, 2);
  assert.deepEqual(cancellationAttempts[0], cancellationAttempts[1]);
  check("Lost cancellation response survives reload and retries the original action");
  await page.unroute("**/bookings/cancel");
  await page.setViewportSize({ width: 390, height: 844 });
  const cancelled = await api("/bookings/get", { reservation_id: reservations[0].reservation_id }, host.token);
  check("Cancellation persists reason and releases nights", cancelled.status === "CANCELLED" && cancelled.cancellation_reason === "Emergency maintenance" && !(await availability()).reserved.some(i => i.start_date === day(10)));
  await page.getByRole("button", { name: "All listings" }).click();
  await snapshot("mobile-listings");
  await page.reload();
  await page.getByRole("button", { name: "Manage listing: Garden studio" }).click();
  await row(0).getByText("Cancelled", { exact: true }).waitFor();
  check("Saved reservation state survives a full browser reload");
  if (output) {
    await writeFile(`${output}/browser-results.json`, JSON.stringify({ checks, property_id: propertyId, reservation_ids: reservations.map(r => r.reservation_id), api_responses_mocked: false, transport_fault_injected: "One real cancellation response dropped after commit" }, null, 2));
    await writeFile(`${output}/demo-account.json`, JSON.stringify({ host_email: hostEmail, password, property_id: propertyId }, null, 2), { mode: 0o600 });
  }
  console.log(`${checks.length} live checks passed`);
} finally { await browser.close(); }
