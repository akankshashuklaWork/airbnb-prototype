// Browser run of the Trips page (/trips) against the real local app, signed in as a throwaway test guest.
// From the repository root:  TAG=after TEST_EMAIL=... TEST_PASSWORD=... node docs/evidence/ui/trips/run-trips-evidence.mjs
// TAG names the run ("before" or "after" the restyle); files are saved as <TAG>-<state>.png and results-<TAG>.json.
// REAL:      the empty state (the test guest has no waitlist entries) and every other request on the page.
// SIMULATED: the populated list and the error state. Playwright answers POST /waitlist/byGuest itself with the entries below
//            (synthetic data, two real seed listing ids and the test guest's real reservation id); nothing is sent to the waitlist service.
import { createRequire } from "node:module";
import { mkdirSync, writeFileSync } from "node:fs";
import { join } from "node:path";

const ROOT = process.env.REPO_ROOT ?? process.cwd();
const require = createRequire(`${ROOT}/frontend/package.json`);
const { chromium } = require("playwright-core");
const AXE = require.resolve("axe-core/axe.min.js");
const OUT = join(ROOT, "docs/evidence/ui/trips");
mkdirSync(OUT, { recursive: true });
const TAG = process.env.TAG ?? "after";
const EMAIL = process.env.TEST_EMAIL, PASSWORD = process.env.TEST_PASSWORD;
if (!EMAIL || !PASSWORD) throw new Error("Set TEST_EMAIL and TEST_PASSWORD");
const RESERVATION = process.env.TEST_RESERVATION_ID ?? "reservation-d0494232-d730-50ca-8710-fb96f9f3212d";

const BASE = "http://localhost:5173";
const VIEWPORTS = { desktop: { width: 1280, height: 900 }, tablet: { width: 768, height: 1024 }, phone: { width: 375, height: 812 } };
const results = { tag: TAG, run_at: new Date().toISOString(), checks: [], notes: [] };
const browser = await chromium.launch({ executablePath: "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome", headless: true });

const inFuture = new Date(Date.now() + 14 * 60 * 1000).toISOString();
const ENTRIES = [
  { waitlist_id: "wl-demo-1", property_id: "property-0ff23e4a-a06e-4729-9957-731768b42320", check_in: "2026-12-20", check_out: "2026-12-23", guest_count: 2, status: "WAITING" },
  { waitlist_id: "wl-demo-2", property_id: "property-635d82fa-3332-467b-8fbf-667304afc38c", check_in: "2026-12-26", check_out: "2026-12-28", guest_count: 3, status: "OFFERED", offer_expires_at: inFuture },
  { waitlist_id: "wl-demo-3", property_id: "property-779a96e7-0a42-4a9d-90e9-d4dc94e7a852", check_in: "2027-01-12", check_out: "2027-01-14", guest_count: 2, status: "ACCEPTED", offer_reservation_id: RESERVATION },
  { waitlist_id: "wl-demo-4", property_id: "property-0ff23e4a-a06e-4729-9957-731768b42320", check_in: "2027-02-02", check_out: "2027-02-05", guest_count: 4, status: "EXPIRED" },
  { waitlist_id: "wl-demo-5", property_id: "property-635d82fa-3332-467b-8fbf-667304afc38c", check_in: "2027-02-14", check_out: "2027-02-16", guest_count: 2, status: "LEFT" },
];

async function login(page) {
  await page.goto(`${BASE}/login`);
  await page.getByLabel("Email").fill(EMAIL);
  await page.getByLabel("Password").fill(PASSWORD);
  await page.getByRole("button", { name: "Log in", exact: true }).click();
  await page.waitForURL((url) => !url.pathname.startsWith("/login"));
}

async function check(page, name) {
  await page.evaluate(async () => { scrollTo(0, 0); await document.fonts.ready; });
  await page.waitForTimeout(300);
  const overflow = await page.evaluate(() => document.documentElement.scrollWidth > innerWidth);
  await page.addScriptTag({ path: AXE });
  const axe = await page.evaluate(async () => {
    const pick = (r) => r.violations.map((v) => ({ id: v.id, impact: v.impact, help: v.help, nodes: v.nodes.map((n) => n.target.join(" ")) }));
    return { whole: pick(await window.axe.run(document)), main: pick(await window.axe.run(document.querySelector("main"))) };
  });
  await page.screenshot({ path: join(OUT, `${TAG}-${name}.png`), fullPage: true });
  results.checks.push({ name, horizontal_overflow: overflow, axe_main_violations: axe.main, axe_whole_page_violations: axe.whole });
  console.log(`${TAG}-${name}: overflow=${overflow} axe(main)=${axe.main.length} axe(page)=${axe.whole.length}`);
}

for (const [label, size] of Object.entries(VIEWPORTS)) {
  const context = await browser.newContext({ viewport: size });
  const page = await context.newPage();
  await login(page);

  // Real: the test guest has no waitlist entries.
  await page.goto(`${BASE}/trips`);
  await page.getByRole("heading", { level: 1 }).waitFor();
  await page.waitForTimeout(1200);
  await check(page, `${label}-empty-real`);

  // Simulated: a populated list in every status.
  await page.route("**/waitlist/byGuest", (route) => route.fulfill({ json: { data: { entries: ENTRIES, page: 1, page_size: 100, total: ENTRIES.length } } }));
  await page.goto(`${BASE}/trips`);
  await page.getByRole("heading", { level: 1 }).waitFor();
  await page.waitForTimeout(1200);
  await check(page, `${label}-populated-simulated`);
  const accept = page.getByRole("button", { name: "Accept offer" });
  const box = await accept.boundingBox();
  const colours = await accept.evaluate((el) => { const s = getComputedStyle(el); return { background: s.backgroundColor, color: s.color }; });
  results.notes.push(`${label}: "Accept offer" button box=${box ? `${Math.round(box.width)}x${Math.round(box.height)}` : "none"} background=${colours.background} text=${colours.color}`);

  // Simulated: the service fails.
  await page.unroute("**/waitlist/byGuest");
  await page.route("**/waitlist/byGuest", (route) => route.fulfill({ status: 503, json: { error: { code: "UNAVAILABLE", message: "The waitlist service is not answering (simulated response)", trace_id: "simulated-trace-trips" } } }));
  await page.goto(`${BASE}/trips`);
  await page.getByRole("heading", { level: 1 }).waitFor();
  await page.getByRole("alert").first().waitFor({ timeout: 8000 });
  await check(page, `${label}-error-simulated`);
  await context.close();
}

await browser.close();
writeFileSync(join(OUT, `results-${TAG}.json`), JSON.stringify(results, null, 2));
console.log("done");
