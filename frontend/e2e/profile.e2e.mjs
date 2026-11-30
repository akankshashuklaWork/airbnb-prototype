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
const password = `Pf-${randomBytes(12).toString("hex")}`;
const guestEmail = `profile-guest-${suffix}@example.test`;
const hostEmail = `profile-host-${suffix}@example.test`;
await api("/guests/create", { first_name: "Asha", last_name: "Rao", email: guestEmail, password, location: "San Jose, CA" }, null, 201);
await api("/hosts/create", { name: "Dev Patel", email: hostEmail, password }, null, 201);

const browser = await chromium.launch({ executablePath: process.env.CHROME_PATH ?? "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome", headless: true });
try {
  const audit = async (page, name) => {
    await page.addScriptTag({ path: require.resolve("axe-core/axe.min.js") });
    const violations = await page.evaluate(async () => (await window.axe.run(document.querySelector("main"), { runOnly: { type: "tag", values: ["wcag2a", "wcag2aa", "wcag21aa"] } })).violations.map(v => v.id));
    assert.deepEqual(violations, [], `${name}: axe violations`);
    assert.equal(await page.evaluate(() => document.documentElement.scrollWidth > innerWidth), false, `${name}: horizontal overflow`);
    check(`${name}: no accessibility violations or overflow`);
  };
  const login = async (page, role, email) => {
    await page.goto(`${base}/account`);
    await page.getByLabel(role === "guest" ? "Guest" : "Host", { exact: true }).check();
    await page.getByLabel("Email", { exact: true }).fill(email);
    await page.getByLabel("Password", { exact: true }).fill(password);
    await page.getByRole("button", { name: "Log in", exact: true }).click();
    await page.getByRole("button", { name: "Edit profile" }).waitFor();
  };

  const page = await browser.newPage({ viewport: { width: 1280, height: 1000 }, reducedMotion: "reduce" });
  page.setDefaultTimeout(15000);
  await login(page, "guest", guestEmail);
  await audit(page, "guest profile view");
  await page.getByRole("button", { name: "Edit profile" }).click();
  await audit(page, "guest profile form");
  await page.getByLabel("First name *").fill("Asha K");
  await page.getByLabel("Phone").fill("+1 408 555 0100");
  await page.getByLabel("Parking").check();
  await page.getByLabel("Usual maximum price per night (USD)").fill("220");
  await page.getByRole("button", { name: "Save profile" }).click();
  await page.getByText("Your profile was saved.").waitFor();
  const guestToken = (await api("/auth/login", { email: guestEmail, password, role: "guest" })).token;
  const guestId = JSON.parse(Buffer.from(guestToken.split(".")[1], "base64url").toString()).sub;
  const stored = await api("/guests/get", { guest_id: guestId }, guestToken);
  check("guest edit is stored", stored.first_name === "Asha K" && stored.phone === "+1 408 555 0100"
    && JSON.stringify(stored.preferences) === JSON.stringify({ amenities: ["parking"], max_price: 220 })
    && stored.location === "San Jose, CA" && stored.email === guestEmail);

  await page.getByRole("button", { name: "Delete account" }).click();
  await page.getByRole("button", { name: "Yes, delete my account" }).click();
  await page.waitForURL(`${base}/`);
  await api("/auth/login", { email: guestEmail, password, role: "guest" }, null, 401);
  check("deleted guest is signed out, sent home and can no longer log in");

  const hostPage = await browser.newPage({ viewport: { width: 1280, height: 1000 }, reducedMotion: "reduce" });
  hostPage.setDefaultTimeout(15000);
  await login(hostPage, "host", hostEmail);
  await hostPage.getByRole("button", { name: "Edit profile" }).click();
  await hostPage.getByLabel("Name *").fill("Dev P. Patel");
  await hostPage.getByLabel("Phone").fill("+1 650 555 0199");
  await hostPage.getByRole("button", { name: "Save profile" }).click();
  await hostPage.getByText("Your profile was saved.").waitFor();
  const hostToken = (await api("/auth/login", { email: hostEmail, password, role: "host" })).token;
  const hostId = JSON.parse(Buffer.from(hostToken.split(".")[1], "base64url").toString()).sub;
  const storedHost = await api("/hosts/get", { host_id: hostId }, hostToken);
  check("host edit is stored and no delete is offered", storedHost.name === "Dev P. Patel" && storedHost.phone === "+1 650 555 0199"
    && await hostPage.getByRole("button", { name: "Delete account" }).count() === 0);
  console.log(JSON.stringify({ result: "passed", checks: checks.length }));
} finally {
  await browser.close();
}
