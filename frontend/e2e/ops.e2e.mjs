import assert from "node:assert/strict";
import { randomBytes, randomUUID } from "node:crypto";
import { createRequire } from "node:module";
import { chromium } from "playwright-core";

const require = createRequire(import.meta.url);
const base = process.env.BASE_URL ?? "http://127.0.0.1:5173";
assert.ok(["localhost", "127.0.0.1"].includes(new URL(base).hostname), "Use an isolated local development server");
const checks = [];
const check = (name, condition = true) => { assert.ok(condition, name); checks.push(name); console.log(`PASS ${name}`); };
const traceId = process.env.TRACE_ID;
assert.ok(traceId, "set TRACE_ID to a stored trace");
const suffix = randomUUID().slice(0, 8);
const password = `Op-${randomBytes(12).toString("hex")}`;
const email = `ops-host-${suffix}@example.test`;
const created = await fetch(`${base}/hosts/create`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ name: "Ops Viewer", email, password }) });
assert.equal(created.status, 201);

const browser = await chromium.launch({ executablePath: process.env.CHROME_PATH ?? "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome", headless: true });
try {
  const page = await browser.newPage({ viewport: { width: 1280, height: 1000 }, reducedMotion: "reduce" });
  page.setDefaultTimeout(15000);
  const audit = async name => {
    await page.addScriptTag({ path: require.resolve("axe-core/axe.min.js") });
    const violations = await page.evaluate(async () => (await window.axe.run(document.querySelector("main"), { runOnly: { type: "tag", values: ["wcag2a", "wcag2aa", "wcag21aa"] } })).violations.map(v => v.id));
    assert.deepEqual(violations, [], `${name}: axe violations`);
    assert.equal(await page.evaluate(() => document.documentElement.scrollWidth > innerWidth), false, `${name}: overflow`);
  };
  await page.goto(`${base}/ops/platform`);
  await page.getByLabel("Host", { exact: true }).check();
  await page.getByLabel("Email", { exact: true }).fill(email);
  await page.getByLabel("Password", { exact: true }).fill(password);
  await page.getByRole("button", { name: "Log in", exact: true }).click();
  await page.getByText("Rejected envelopes").waitFor();
  await audit("platform");
  await page.getByRole("heading", { name: "Consumer lag" }).waitFor();
  check("platform dashboard shows live numbers and consumer lag");
  await page.getByRole("link", { name: "AI debates" }).click();
  await page.getByText("Dissent rate").waitFor();
  await audit("ai");
  check("AI dashboard shows debate numbers");
  await page.getByRole("link", { name: "Trace explorer" }).click();
  await page.getByLabel("Trace ID").fill(traceId);
  await page.getByRole("button", { name: "Show trace" }).click();
  await page.getByText(/recorded steps?$/).waitFor();
  await audit("trace");
  const rows = await page.getByRole("row").count();
  check(`trace explorer lists ${rows - 1} recorded steps for a real debate`, rows > 5);
  console.log(JSON.stringify({ result: "passed", checks: checks.length }));
} finally {
  await browser.close();
}
