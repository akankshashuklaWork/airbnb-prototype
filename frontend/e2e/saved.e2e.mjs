import assert from "node:assert/strict";
import { randomBytes, randomUUID } from "node:crypto";
import { createRequire } from "node:module";
import { mkdir, writeFile } from "node:fs/promises";
import { isAbsolute, relative, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import { chromium } from "playwright-core";

const require = createRequire(import.meta.url);
const base = process.env.BASE_URL ?? "http://127.0.0.1:5173";
assert.ok(["localhost", "127.0.0.1"].includes(new URL(base).hostname), "Use an isolated local development server");
const out = process.env.EVIDENCE_DIR;
if (out) {
  assert.ok(isAbsolute(out) && relative(fileURLToPath(new URL("../../", import.meta.url)), resolve(out)).startsWith(".."), "Evidence must be outside the repository");
  await mkdir(out, { recursive: true });
}
const scans = [];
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
async function activate(page, target) {
  for (let n = 0; n < 100; n++) {
    if (await target.evaluate(el => el === document.activeElement)) { await page.keyboard.press("Enter"); return; }
    await page.keyboard.press("Tab");
  }
  assert.fail("Control cannot be reached by keyboard");
}
async function scan(page, width, state, source = "real local APIs") {
  await page.evaluate(() => document.fonts.ready);
  await page.evaluate(() => new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve))));
  if (!await page.evaluate(() => !!window.axe)) await page.addScriptTag({ path: require.resolve("axe-core/axe.min.js") });
  const result = await page.evaluate(async () => ({
    violations: (await window.axe.run(document)).violations.map(v => ({ id: v.id, targets: v.nodes.map(n => n.target) })),
    overflow: document.documentElement.scrollWidth - innerWidth,
  }));
  scans.push({ width, state, source, ...result });
  if (out) await page.screenshot({ path: `${out}/${state}-${width}.png`, fullPage: true });
  assert.deepEqual(result.violations, [], `${state} at ${width}: axe violations`);
  assert.equal(result.overflow, 0, `${state} at ${width}: horizontal overflow`);
}
try {
  for (const width of [375, 768, 1280]) {
    for (const listing of listings) await api("/properties/save", { property_id: listing.property_id, action: "save" }, guest.token);
    const context = await browser.newContext({ viewport: { width, height: 1000 }, reducedMotion: "reduce" });
    await context.addInitScript(session => sessionStorage.setItem("airbnb-prototype.session", JSON.stringify(session)), {
      token: guest.token, expiresAt: Date.now() + guest.expires_in * 1000, user: guest.user,
    });
    const page = await context.newPage();
    page.setDefaultTimeout(15000);
    await page.goto(`${base}/saved`);
    await page.getByText("2 saved stays").waitFor();
    await scan(page, width, "populated");
    await activate(page, page.getByRole("button", { name: `Remove ${listings[0].title} from saved` }));
    await page.getByText("1 saved stay").waitFor();
    check(`removal restores keyboard focus ${width}`, await page.getByRole("heading", { level: 1, name: "Saved", exact: true }).evaluate(el => el === document.activeElement));
    const remaining = await api("/properties/saved", { page: 1, page_size: 50 }, guest.token);
    check(`removal persists ${width}`, remaining.length === 1 && remaining[0].property_id === listings[1].property_id);
    await scan(page, width, "removed");
    await activate(page, page.getByRole("link", { name: "San Jose, CA", exact: true }));
    await page.waitForURL(`${base}/property/${listings[1].property_id}`);
    await activate(page, page.getByRole("button", { name: "Remove stay from saved", exact: true }));
    await page.getByRole("button", { name: "Save stay", exact: true }).waitFor();
    await activate(page, page.getByRole("button", { name: "Save stay", exact: true }));
    await page.getByRole("button", { name: "Remove stay from saved", exact: true }).waitFor();
    check(`property can be unsaved and saved with keyboard ${width}`);
    await page.goto(`${base}/saved`);
    await activate(page, page.getByRole("button", { name: `Remove ${listings[1].title} from saved` }));
    await page.getByRole("heading", { name: "No saved stays yet" }).waitFor();
    check(`empty list keeps keyboard focus ${width}`, await page.getByRole("heading", { level: 1, name: "Saved", exact: true }).evaluate(el => el === document.activeElement));
    await scan(page, width, "empty");
    await page.route("**/properties/saved", route => route.fulfill({ status: 503, contentType: "application/json", body: JSON.stringify({ error: { code: "DATABASE_UNAVAILABLE", message: "Saved stays temporarily unavailable" } }) }));
    await page.reload();
    await page.getByText("Saved stays temporarily unavailable").waitFor();
    await scan(page, width, "error", "controlled 503 response; other APIs real");
    await page.unroute("**/properties/saved");
    await activate(page, page.getByRole("button", { name: "Try again", exact: true }));
    await page.getByRole("heading", { name: "No saved stays yet" }).waitFor();
    check(`error retry loads real empty list ${width}`);
    await context.close();
    const hostContext = await browser.newContext({ viewport: { width, height: 1000 }, reducedMotion: "reduce" });
    await hostContext.addInitScript(session => sessionStorage.setItem("airbnb-prototype.session", JSON.stringify(session)), {
      token: host.token, expiresAt: Date.now() + host.expires_in * 1000, user: host.user,
    });
    const hostPage = await hostContext.newPage();
    await hostPage.goto(`${base}/saved`);
    await hostPage.getByRole("heading", { level: 2, name: "Saved stays are for guest accounts" }).waitFor();
    await scan(hostPage, width, "host-guard");
    await hostContext.close();
  }
  console.log(JSON.stringify({ result: "passed", checks: checks.length, scans: scans.length }));
} finally {
  if (out) await writeFile(`${out}/results.json`, JSON.stringify({ checks, scans }, null, 2));
  await browser.close();
}
