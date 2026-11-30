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
const password = `Hl-${randomBytes(12).toString("hex")}`;
const email = `listings-host-${suffix}@example.test`;
const title = `Lake cabin ${suffix}`;
await api("/hosts/create", { name: "Listings Demo Host", email, password }, null, 201);
const host = await api("/auth/login", { email, password, role: "host" });

const browser = await chromium.launch({ executablePath: process.env.CHROME_PATH ?? "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome", headless: true });
try {
  const page = await browser.newPage({ viewport: { width: 1280, height: 1000 }, reducedMotion: "reduce" });
  page.setDefaultTimeout(15000);
  const audit = async name => {
    await page.addScriptTag({ path: require.resolve("axe-core/axe.min.js") });
    const violations = await page.evaluate(async () => (await window.axe.run(document.querySelector("main"), { runOnly: { type: "tag", values: ["wcag2a", "wcag2aa", "wcag21aa"] } })).violations.map(v => v.id));
    assert.deepEqual(violations, [], `${name}: axe violations`);
    assert.equal(await page.evaluate(() => document.documentElement.scrollWidth > innerWidth), false, `${name}: horizontal overflow`);
    check(`${name}: no accessibility violations or overflow`);
  };

  await page.goto(`${base}/host`);
  await page.getByLabel("Host", { exact: true }).check();
  await page.getByLabel("Email", { exact: true }).fill(email);
  await page.getByLabel("Password", { exact: true }).fill(password);
  await page.getByRole("button", { name: "Log in", exact: true }).click();
  await page.getByRole("button", { name: "Add a listing" }).click();
  await page.getByRole("heading", { name: "New listing" }).waitFor();
  await audit("new listing form");

  await page.getByLabel("Title *").fill(title);
  await page.getByLabel("Description *").fill("A quiet cabin by the lake.");
  await page.getByLabel("Property type").selectOption("CABIN");
  await page.getByLabel("Street address *").fill("9 Shore Road");
  await page.getByLabel("City *").fill("Tahoe City");
  await page.getByLabel("State *").fill("CA");
  await page.getByLabel("Guests *").fill("4");
  await page.getByLabel("Bathrooms *").fill("1.5");
  await page.getByLabel("Nightly price (USD) *").fill("189.99");
  await page.getByLabel("Cleaning fee (USD) *").fill("40");
  await page.getByLabel("Wifi").check();
  await page.getByLabel("Fireplace").check();
  await page.getByRole("button", { name: "Create listing" }).click();
  await page.getByRole("button", { name: `Manage listing: ${title}` }).waitFor();
  const owned = await api("/properties/search", { host_id: host.user.id, page: 1, page_size: 10 }, host.token);
  assert.equal(owned.length, 1);
  const propertyId = owned[0].property_id;
  const created = await api("/properties/get", { property_id: propertyId });
  check("created listing is stored with the entered values", created.title === title && created.nightly_price === 189.99
    && created.bathrooms === 1.5 && created.property_type === "CABIN" && created.city === "Tahoe City"
    && JSON.stringify(created.amenities.sort()) === JSON.stringify(["fireplace", "wifi"]) && created.row_version === 1);

  await page.getByRole("button", { name: `Manage listing: ${title}` }).click();
  await page.getByRole("button", { name: "Details" }).click();
  await page.getByRole("heading", { name: "Listing details" }).waitFor();
  await audit("listing details form");
  await page.getByLabel("Nightly price (USD) *").fill("205");
  await page.getByLabel("Status").selectOption("INACTIVE");
  await page.getByRole("button", { name: "Save changes" }).click();
  await page.getByRole("heading", { name: "Listing details" }).waitFor({ state: "detached" });
  const edited = await api("/properties/get", { property_id: propertyId });
  check("edit saved only the changed fields with a new version", edited.nightly_price === 205 && edited.status === "INACTIVE"
    && edited.title === title && edited.row_version === 2);

  await page.getByRole("button", { name: "Details" }).click();
  await page.getByRole("heading", { name: "Listing details" }).waitFor();
  await page.getByRole("button", { name: "Delete listing" }).click();
  await page.getByRole("button", { name: "Yes, delete this listing" }).click();
  await page.getByRole("heading", { name: "Your listings" }).waitFor();
  await page.getByText("Add your first listing to start taking reservations.").waitFor();
  await api("/properties/get", { property_id: propertyId }, null, 404);
  check("deleted listing is gone from the host's list and from the public API");
  console.log(JSON.stringify({ result: "passed", checks: checks.length, property_id: propertyId }));
} finally {
  await browser.close();
}
