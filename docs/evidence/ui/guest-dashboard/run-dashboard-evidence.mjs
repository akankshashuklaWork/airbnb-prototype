// Browser run of the guest dashboard (/dashboard) against the real local app, signed in as a throwaway test guest.
// From the repository root:  TAG=after TEST_EMAIL=... TEST_PASSWORD=... node docs/evidence/ui/guest-dashboard/run-dashboard-evidence.mjs
// TAG names the run ("before" or "after" the restyle); files are saved as <TAG>-<width>-<state>.png and results-<TAG>.json.
// REAL:      the "real" state: every request is answered by the running services for the test guest (one pending reservation).
// SIMULATED: "populated-simulated" (stays, saved places and conversations) and "saved-error-simulated" (503 on the saved list).
//            Playwright answers POST /bookings/byGuest, /properties/saved and /threads/byUser itself with synthetic rows
//            (two real seed listing ids); nothing is sent to those services for those states.
import { createRequire } from "node:module";
import { mkdirSync, writeFileSync } from "node:fs";
import { join } from "node:path";

const ROOT = process.env.REPO_ROOT ?? process.cwd();
const require = createRequire(`${ROOT}/frontend/package.json`);
const { chromium } = require("playwright-core");
const AXE = require.resolve("axe-core/axe.min.js");
const OUT = join(ROOT, "docs/evidence/ui/guest-dashboard");
mkdirSync(OUT, { recursive: true });
const TAG = process.env.TAG ?? "after";
const EMAIL = process.env.TEST_EMAIL, PASSWORD = process.env.TEST_PASSWORD;
if (!EMAIL || !PASSWORD) throw new Error("Set TEST_EMAIL and TEST_PASSWORD");

const BASE = "http://localhost:5173";
const VIEWPORTS = { desktop: { width: 1280, height: 900 }, tablet: { width: 768, height: 1024 }, phone: { width: 375, height: 812 } };
const results = { tag: TAG, run_at: new Date().toISOString(), checks: [], notes: [] };
const browser = await chromium.launch({ executablePath: "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome", headless: true });

const P1 = "property-0ff23e4a-a06e-4729-9957-731768b42320", P2 = "property-635d82fa-3332-467b-8fbf-667304afc38c";
const stay = (id, property, from, to, status, extra = {}) => ({ guest_id: "x", reservation_id: id, property_id: property, check_in: from, check_out: to, guest_count: 2, status, ...extra });
const UPCOMING = [stay("res-demo-1", P1, "2026-12-20", "2026-12-23", "CONFIRMED"), stay("res-demo-2", P2, "2027-01-12", "2027-01-14", "PENDING")];
const HISTORY = [stay("res-demo-3", P1, "2026-10-02", "2026-10-05", "CONFIRMED", { review_prompt: true }), stay("res-demo-4", P2, "2026-09-10", "2026-09-12", "CANCELLED")];
const SAVED = [
  { property_id: P1, title: "Audit lakeside cabin", city: "Audit Town", state: "CA", nightly_price: 120, status: "ACTIVE" },
  { property_id: P2, title: "Garden loft near downtown", city: "San Jose", state: "CA", nightly_price: 189.5, status: "ACTIVE" },
];
const THREADS = [
  { thread_id: "th-demo-1", participants: [{ user_id: "host-demo", role: "host" }], property_id: P1, unread_count: 2, last_message: { message_text: "Welcome! Check-in is any time after 3pm.", timestamp: "2026-11-28T12:00:00Z" } },
  { thread_id: "th-demo-2", participants: [{ user_id: "host-demo-2", role: "host" }], property_id: null, unread_count: 0, last_message: { message_text: "Thanks for staying with us.", timestamp: "2026-11-20T09:30:00Z" } },
];
const page = (rows, size = 3) => ({ data: rows, page: { page: 1, page_size: size, total: rows.length } });

async function login(p) {
  await p.goto(`${BASE}/login`);
  await p.getByLabel("Email").fill(EMAIL);
  await p.getByLabel("Password").fill(PASSWORD);
  await p.getByRole("button", { name: "Log in", exact: true }).click();
  await p.waitForURL((url) => !url.pathname.startsWith("/login"));
}
async function settled(p) {
  await p.getByRole("heading", { name: "Guest dashboard", level: 1 }).waitFor();
  await p.waitForFunction(() => !document.querySelector('[role="status"][aria-label^="Loading"]'), null, { timeout: 15000 }).catch(() => results.notes.push("a loading placeholder was still shown after 15 s"));
  await p.waitForTimeout(2500);
}
async function check(p, name) {
  await p.evaluate(async () => { scrollTo(0, 0); await document.fonts.ready; });
  await p.waitForTimeout(300);
  const overflow = await p.evaluate(() => document.documentElement.scrollWidth > innerWidth);
  await p.addScriptTag({ path: AXE });
  const axe = await p.evaluate(async () => {
    const pick = (r) => r.violations.map((v) => ({ id: v.id, impact: v.impact, help: v.help, nodes: v.nodes.map((n) => n.target.join(" ")) }));
    return { whole: pick(await window.axe.run(document)), main: pick(await window.axe.run(document.querySelector("main"))) };
  });
  await p.screenshot({ path: join(OUT, `${TAG}-${name}.png`), fullPage: true });
  results.checks.push({ name, horizontal_overflow: overflow, axe_main_violations: axe.main, axe_whole_page_violations: axe.whole });
  console.log(`${TAG}-${name}: overflow=${overflow} axe(main)=${axe.main.length} axe(page)=${axe.whole.length}`);
}

for (const [label, size] of Object.entries(VIEWPORTS)) {
  const context = await browser.newContext({ viewport: size });
  const p = await context.newPage();
  await login(p);

  await p.goto(`${BASE}/dashboard`);
  await settled(p);
  await check(p, `${label}-real`);

  await p.route("**/bookings/byGuest", (route) => route.fulfill({ json: page(JSON.parse(route.request().postData() ?? "{}").upcoming ? UPCOMING : HISTORY) }));
  await p.route("**/properties/saved", (route) => route.fulfill({ json: page(SAVED) }));
  await p.route("**/threads/byUser", (route) => route.fulfill({ json: page(THREADS, 20) }));
  await p.goto(`${BASE}/dashboard`);
  await settled(p);
  await check(p, `${label}-populated-simulated`);
  await p.unroute("**/properties/saved");

  await p.route("**/properties/saved", (route) => route.fulfill({ status: 503, json: { error: { code: "UNAVAILABLE", message: "Saved places are not available right now (simulated response)", trace_id: "simulated-trace-dash" } } }));
  await p.goto(`${BASE}/dashboard`);
  await settled(p);
  await check(p, `${label}-saved-error-simulated`);
  await context.close();
}

await browser.close();
writeFileSync(join(OUT, `results-${TAG}.json`), JSON.stringify(results, null, 2));
console.log("done");
