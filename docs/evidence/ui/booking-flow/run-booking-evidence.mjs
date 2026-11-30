// Browser run of the booking flow against the real local app. Saves screenshots and the real axe results.
// Credentials come from TEST_EMAIL / TEST_PASSWORD and are never printed. PROP_A / PROP_B are listings of the local seed data.
// SKIP_REAL=1 skips the one real booking request; RESULTS_NAME sets the results file name.
import { createRequire } from "node:module";
import { readFileSync, mkdirSync, writeFileSync } from "node:fs";
import { join } from "node:path";

const ROOT = process.env.REPO_ROOT ?? process.cwd();
const require = createRequire(`${ROOT}/frontend/package.json`);
const { chromium } = require("playwright-core");
const AXE = require.resolve("axe-core/axe.min.js");
const OUT = join(ROOT, "docs/evidence/ui/booking-flow");
mkdirSync(OUT, { recursive: true });
const EMAIL = process.env.TEST_EMAIL, PASSWORD = process.env.TEST_PASSWORD; // a throwaway guest created through /register/guest; never commit these
if (!EMAIL || !PASSWORD) throw new Error("Set TEST_EMAIL and TEST_PASSWORD");

const BASE = "http://localhost:5173";
const PROP_A = "property-0ff23e4a-a06e-4729-9957-731768b42320"; // never submitted for real
const PROP_B = "property-635d82fa-3332-467b-8fbf-667304afc38c"; // the one real request goes here
const VIEWPORTS = { desktop: { width: 1280, height: 900 }, tablet: { width: 768, height: 1024 }, phone: { width: 375, height: 812 } };
const results = { run_at: new Date().toISOString(), checks: [], notes: [] };

const browser = await chromium.launch({ executablePath: "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome", headless: true });

async function login(page) {
  await page.goto(`${BASE}/login`);
  await page.getByLabel("Email").fill(EMAIL);
  await page.getByLabel("Password").fill(PASSWORD);
  await page.getByRole("button", { name: "Log in", exact: true }).click();
  await page.waitForURL((url) => !url.pathname.startsWith("/login"));
}

async function check(page, name) {
  await page.evaluate(async () => { scrollTo(0, 0); await document.fonts.ready; });
  await page.waitForTimeout(250);
  const overflow = await page.evaluate(() => document.documentElement.scrollWidth > innerWidth);
  await page.addScriptTag({ path: AXE });
  const axe = await page.evaluate(async () => {
    const pick = (r) => r.violations.map((v) => ({ id: v.id, impact: v.impact, help: v.help, nodes: v.nodes.map((n) => n.target.join(" ")) }));
    const whole = pick(await window.axe.run(document));
    const main = pick(await window.axe.run(document.querySelector("main")));
    return { whole, main };
  });
  await page.screenshot({ path: join(OUT, `${name}.png`), fullPage: true });
  results.checks.push({ name, horizontal_overflow: overflow, axe_main_violations: axe.main, axe_whole_page_violations: axe.whole });
  console.log(`${name}: overflow=${overflow} axe(main)=${axe.main.length} axe(page)=${axe.whole.length}`);
}

const trip = (id, from, to) => `${BASE}/book/${id}?check_in=${from}&check_out=${to}&guests=2`;
async function toStep(page, heading) {
  await page.getByRole("heading", { name: heading }).waitFor({ timeout: 15000 });
}

for (const [label, size] of Object.entries(VIEWPORTS)) {
  const context = await browser.newContext({ viewport: size });
  const page = await context.newPage();
  await login(page);
  await page.goto(trip(PROP_A, "2026-12-10", "2026-12-13"));
  await toStep(page, "Review your trip");
  await check(page, `${label}-step1-review`);
  await page.getByRole("button", { name: "Continue", exact: true }).click();
  await toStep(page, "Say hello to your host");
  await page.getByLabel("Message to your host (optional)").fill("Arriving around six.");
  await check(page, `${label}-step2-message`);
  await page.getByRole("button", { name: "Continue", exact: true }).click();
  await toStep(page, "Confirm and request");
  await check(page, `${label}-step3-confirm`);

  if (label !== "tablet") {
    // Simulated failure: the request is answered by the test (503), nothing reaches the booking service.
    await page.route("**/bookings/request", (route) => route.fulfill({ status: 503, json: { error: { code: "UNAVAILABLE", message: "Please retry (simulated response)", trace_id: "simulated-trace-1" } } }));
    await page.getByRole("button", { name: "Request to book" }).click();
    await page.getByText("Your request needs attention").waitFor({ timeout: 10000 });
    await check(page, `${label}-step3-error-simulated`);
    await page.unroute("**/bookings/request");
    await page.reload();
    await toStep(page, "Confirm and request");
    const saved = await page.getByText("Your request is saved in this tab").isVisible();
    results.notes.push(`${label}: saved-request note visible after reload = ${saved}`);
    await check(page, `${label}-step3-saved-request-after-reload`);
  }
  await context.close();
}

// One real request, from the test guest, to PROP_B. Then the status page at all three widths.
if (!process.env.SKIP_REAL) {
  const context = await browser.newContext({ viewport: VIEWPORTS.desktop });
  const page = await context.newPage();
  await login(page);
  await page.goto(trip(PROP_B, "2027-01-12", "2027-01-14"));
  await toStep(page, "Review your trip");
  await page.getByRole("button", { name: "Continue", exact: true }).click();
  await toStep(page, "Say hello to your host");
  await page.getByRole("button", { name: "Continue", exact: true }).click();
  await toStep(page, "Confirm and request");
  await page.getByRole("button", { name: "Request to book" }).click();
  await page.waitForURL(/\/trips\//, { timeout: 20000 });
  await page.waitForTimeout(6000);
  results.notes.push(`real request status page: ${new URL(page.url()).pathname}`);
  results.notes.push(`status text: ${(await page.locator("main").innerText()).replace(/\s+/g, " ").slice(0, 300)}`);
  for (const [label, size] of Object.entries(VIEWPORTS)) {
    await page.setViewportSize(size);
    await page.waitForTimeout(400);
    await check(page, `${label}-status-page`);
  }
  await context.close();
}

await browser.close();
writeFileSync(join(OUT, process.env.RESULTS_NAME ?? "results.json"), JSON.stringify(results, null, 2));
console.log("done; results.json written");
