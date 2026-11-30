import assert from "node:assert/strict";
import { randomBytes, randomUUID } from "node:crypto";
import { createRequire } from "node:module";
import { chromium } from "playwright-core";

const require = createRequire(import.meta.url);
const base = process.env.BASE_URL ?? "http://127.0.0.1:5173";
assert.ok(["localhost", "127.0.0.1"].includes(new URL(base).hostname), "Use an isolated local development server");
const checks = [];
const check = (name, condition = true) => { assert.ok(condition, name); checks.push(name); console.log(`PASS ${name}`); };

async function api(path, body, token, key, expected = 200) {
  const response = await fetch(base + path, {
    method: "POST",
    headers: { "Content-Type": "application/json", ...(token ? { Authorization: `Bearer ${token}` } : {}), ...(key ? { "Idempotency-Key": key } : {}) },
    body: JSON.stringify(body),
    signal: AbortSignal.timeout(20000),
  });
  const result = await response.json();
  assert.equal(response.status, expected, `${path}: ${JSON.stringify(result.error ?? {})}`);
  return result.data;
}

const suffix = randomUUID().slice(0, 8);
const password = `Cx-${randomBytes(12).toString("hex")}`;
const hostEmail = `cancel-host-${suffix}@example.test`;
const guestEmail = `cancel-guest-${suffix}@example.test`;
await api("/hosts/create", { name: "Cancel Demo Host", email: hostEmail, password }, null, null, 201);
await api("/guests/create", { first_name: "Cancel", last_name: "Guest", email: guestEmail, password }, null, null, 201);
const host = await api("/auth/login", { email: hostEmail, password, role: "host" });
const guest = await api("/auth/login", { email: guestEmail, password, role: "guest" });
const listing = await api("/properties/create", {
  title: `Cancel test ${suffix}`, description: "Listing for the guest cancellation check.", property_type: "APARTMENT",
  address_line: "4 Cancel Way", city: "San Jose", state: "CA", capacity: 4, bedrooms: 1, bathrooms: 1,
  nightly_price: 120, cleaning_fee: 20, amenities: ["wifi"], images: [], status: "ACTIVE",
}, host.token, null, 201);
const day = offset => new Date(Date.now() + offset * 86400000).toISOString().slice(0, 10);

async function request(checkIn, checkOut) {
  const receipt = await api("/bookings/request", { property_id: listing.property_id, check_in: checkIn, check_out: checkOut, guest_count: 2 }, guest.token, randomUUID(), 202);
  for (let attempt = 0; attempt < 30; attempt++) {
    const rows = await api("/bookings/byGuest", { guest_id: guest.user.id }, guest.token);
    const row = rows.find(item => item.reservation_id === receipt.reservation_id);
    if (row?.status === "PENDING") return row;
    await new Promise(resolve => setTimeout(resolve, 1000));
  }
  throw new Error("the booking worker did not create the reservation");
}
const nights = async (start, end) => (await api("/properties/availability", { action: "QUERY", property_id: listing.property_id, start_date: start, end_date: end })).is_available;

const first = await request(day(60), day(62));
const second = await request(day(70), day(73));

const browser = await chromium.launch({ executablePath: process.env.CHROME_PATH ?? "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome", headless: true });
try {
  const page = await browser.newPage({ viewport: { width: 1280, height: 1000 }, reducedMotion: "reduce" });
  page.setDefaultTimeout(20000);
  await page.goto(`${base}/trips/${first.reservation_id}`);
  await page.getByLabel("Guest", { exact: true }).check();
  await page.getByLabel("Email", { exact: true }).fill(guestEmail);
  await page.getByLabel("Password", { exact: true }).fill(password);
  await page.getByRole("button", { name: "Log in", exact: true }).click();
  await page.getByRole("button", { name: "Cancel request" }).click();
  await page.addScriptTag({ path: require.resolve("axe-core/axe.min.js") });
  const violations = await page.evaluate(async () => (await window.axe.run(document.querySelector("main"), { runOnly: { type: "tag", values: ["wcag2a", "wcag2aa", "wcag21aa"] } })).violations.map(v => v.id));
  check("cancel form has no accessibility violations", violations.length === 0);
  await page.getByLabel("Reason (optional)").fill("Plans changed");
  await page.getByRole("button", { name: "Yes, cancel my request" }).click();
  await page.getByText("This reservation was cancelled").waitFor();
  const withdrawn = await api("/bookings/get", { reservation_id: first.reservation_id }, guest.token);
  check("pending request is withdrawn with the guest's reason", withdrawn.status === "CANCELLED" && withdrawn.cancelled_by === "guest"
    && withdrawn.cancellation_reason === "Plans changed");

  await api("/bookings/approve", { reservation_id: second.reservation_id, expected_row_version: second.row_version }, host.token, randomUUID());
  check("approved stay holds its nights", await nights(day(70), day(73)) === false);
  await page.goto(`${base}/trips/${second.reservation_id}`);
  await page.getByText("Your stay is confirmed").waitFor();
  await page.getByText(/Free cancellation until/).waitFor();
  await page.getByRole("button", { name: "Cancel stay" }).click();
  await page.getByRole("button", { name: "Yes, cancel my stay" }).click();
  await page.getByText("This reservation was cancelled").waitFor();
  const stay = await api("/bookings/get", { reservation_id: second.reservation_id }, guest.token);
  check("confirmed stay is cancelled by the guest and its nights are free again", stay.status === "CANCELLED" && stay.cancelled_by === "guest"
    && await nights(day(70), day(73)) === true);
  console.log(JSON.stringify({ result: "passed", checks: checks.length, reservations: [first.reservation_id, second.reservation_id] }));
} finally {
  await browser.close();
}
