import assert from "node:assert/strict";
import { randomBytes, randomUUID } from "node:crypto";
import { createRequire } from "node:module";
import { chromium } from "playwright-core";

const require = createRequire(import.meta.url);
const base = process.env.BASE_URL ?? "http://127.0.0.1:5173";
assert.ok(["localhost", "127.0.0.1"].includes(new URL(base).hostname), "Use an isolated local development server");
const checks = [];
const check = (name, condition = true) => { assert.ok(condition, name); checks.push(name); console.log(`PASS ${name}`); };

async function api(path, body, token, expected = 200) {
  const response = await fetch(base + path, {
    method: "POST",
    headers: { "Content-Type": "application/json", ...(token ? { Authorization: `Bearer ${token}` } : {}) },
    body: JSON.stringify(body),
    signal: AbortSignal.timeout(20000),
  });
  const result = await response.json();
  assert.equal(response.status, expected, `${path}: ${JSON.stringify(result.error ?? {})}`);
  return result.data;
}

const suffix = randomUUID().slice(0, 8);
const password = `Sv-${randomBytes(12).toString("hex")}`;
const hostEmail = `saved-host-${suffix}@example.test`;
const guestEmail = `saved-guest-${suffix}@example.test`;
await api("/hosts/create", { name: "Saved Demo Host", email: hostEmail, password }, null, 201);
await api("/guests/create", { first_name: "Saved", last_name: "Guest", email: guestEmail, password }, null, 201);
const host = await api("/auth/login", { email: hostEmail, password, role: "host" });
const guest = await api("/auth/login", { email: guestEmail, password, role: "guest" });
const listings = [];
for (const title of [`Saved loft ${suffix}`, `Saved cottage ${suffix}`]) {
  listings.push(await api("/properties/create", {
    title, description: "Listing for the saved page check.", property_type: "LOFT", address_line: "6 Saved St",
    city: "San Jose", state: "CA", capacity: 2, bedrooms: 1, bathrooms: 1, nightly_price: 150, cleaning_fee: 0,
    amenities: ["wifi"], images: [], status: "ACTIVE",
  }, host.token, 201));
}
for (const listing of listings) await api("/properties/save", { property_id: listing.property_id, action: "save" }, guest.token);

const browser = await chromium.launch({ executablePath: process.env.CHROME_PATH ?? "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome", headless: true });
try {
  const page = await browser.newPage({ viewport: { width: 1280, height: 1000 }, reducedMotion: "reduce" });
  page.setDefaultTimeout(15000);
  await page.goto(`${base}/saved`);
  await page.getByLabel("Guest", { exact: true }).check();
  await page.getByLabel("Email", { exact: true }).fill(guestEmail);
  await page.getByLabel("Password", { exact: true }).fill(password);
  await page.getByRole("button", { name: "Log in", exact: true }).click();
  await page.getByText(listings[0].title).waitFor();
  check("saved page lists both saved stays", await page.getByText("2 saved stays").count() === 1 && await page.getByText(listings[1].title).count() === 1);
  await page.addScriptTag({ path: require.resolve("axe-core/axe.min.js") });
  const violations = await page.evaluate(async () => (await window.axe.run(document.querySelector("main"), { runOnly: { type: "tag", values: ["wcag2a", "wcag2aa", "wcag21aa"] } })).violations.map(v => v.id));
  check("saved page has no accessibility violations or overflow", violations.length === 0
    && !(await page.evaluate(() => document.documentElement.scrollWidth > innerWidth)));
  await page.getByRole("button", { name: `Remove ${listings[0].title} from saved` }).click();
  await page.getByText("1 saved stay").waitFor();
  const remaining = await api("/properties/saved", { page: 1, page_size: 50 }, guest.token);
  check("removing a stay unsaves it on the server", remaining.length === 1 && remaining[0].property_id === listings[1].property_id
    && await page.getByText(listings[0].title).count() === 0);
  await page.getByRole("link", { name: "San Jose, CA" }).first().click();
  await page.waitForURL(`${base}/property/${listings[1].property_id}`);
  check("a saved stay opens its property page");
  console.log(JSON.stringify({ result: "passed", checks: checks.length }));
} finally {
  await browser.close();
}
