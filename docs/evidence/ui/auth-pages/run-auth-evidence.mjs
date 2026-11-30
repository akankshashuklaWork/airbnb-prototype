// Browser run of the log-in and sign-up pages against the real local app (frontend dev server + running services).
// From the repository root:  TEST_EMAIL=... TEST_PASSWORD=... node docs/evidence/ui/auth-pages/run-auth-evidence.mjs
// TEST_EMAIL / TEST_PASSWORD belong to a throwaway guest created through /register/guest; never printed, never committed.
// The wrong-password check sends a made-up email and password to the real login route; it creates nothing.
import { createRequire } from "node:module";
import { mkdirSync, writeFileSync } from "node:fs";
import { join } from "node:path";

const ROOT = process.env.REPO_ROOT ?? process.cwd();
const require = createRequire(`${ROOT}/frontend/package.json`);
const { chromium } = require("playwright-core");
const AXE = require.resolve("axe-core/axe.min.js");
const OUT = join(ROOT, "docs/evidence/ui/auth-pages");
mkdirSync(OUT, { recursive: true });
const EMAIL = process.env.TEST_EMAIL, PASSWORD = process.env.TEST_PASSWORD;
if (!EMAIL || !PASSWORD) throw new Error("Set TEST_EMAIL and TEST_PASSWORD");

const BASE = "http://localhost:5173";
const VIEWPORTS = { desktop: { width: 1280, height: 900 }, tablet: { width: 768, height: 1024 }, phone: { width: 375, height: 812 } };
const results = { run_at: new Date().toISOString(), checks: [], notes: [] };
const browser = await chromium.launch({ executablePath: "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome", headless: true });

async function check(page, name) {
  await page.evaluate(async () => { scrollTo(0, 0); await document.fonts.ready; });
  await page.waitForTimeout(250);
  const overflow = await page.evaluate(() => document.documentElement.scrollWidth > innerWidth);
  await page.addScriptTag({ path: AXE });
  const axe = await page.evaluate(async () => {
    const pick = (r) => r.violations.map((v) => ({ id: v.id, impact: v.impact, help: v.help, nodes: v.nodes.map((n) => n.target.join(" ")) }));
    return { whole: pick(await window.axe.run(document)), main: pick(await window.axe.run(document.querySelector("main"))) };
  });
  await page.screenshot({ path: join(OUT, `${name}.png`), fullPage: true });
  results.checks.push({ name, horizontal_overflow: overflow, axe_main_violations: axe.main, axe_whole_page_violations: axe.whole });
  console.log(`${name}: overflow=${overflow} axe(main)=${axe.main.length} axe(page)=${axe.whole.length}`);
}

for (const [label, size] of Object.entries(VIEWPORTS)) {
  const context = await browser.newContext({ viewport: size });
  const page = await context.newPage();

  await page.goto(`${BASE}/login`);
  await page.getByRole("heading", { name: "Log in", level: 1 }).waitFor();
  await check(page, `${label}-login`);

  await page.getByRole("radio", { name: "Host" }).check();
  results.notes.push(`${label}: Host radio checked = ${await page.getByRole("radio", { name: "Host" }).isChecked()}`);
  await check(page, `${label}-login-host-selected`);
  await page.getByRole("radio", { name: "Guest" }).check();

  await page.getByRole("button", { name: "Log in", exact: true }).click();
  await page.getByText("Enter a valid email address").waitFor();
  await check(page, `${label}-login-validation-errors`);

  await page.getByLabel("Email").fill("nobody-ui-check@example.test"); // an address that does not exist, so no real account name appears in the screenshots
  await page.getByLabel("Password").fill("not-the-real-password");
  await page.getByRole("button", { name: "Log in", exact: true }).click();
  await page.getByRole("alert").first().waitFor({ timeout: 10000 });
  results.notes.push(`${label}: real wrong-password message = ${(await page.getByRole("alert").first().innerText()).replace(/\s+/g, " ").slice(0, 120)}`);
  await check(page, `${label}-login-wrong-password-real`);

  await page.goto(`${BASE}/register/guest`);
  await page.getByRole("heading", { name: "Create your guest account", level: 1 }).waitFor();
  await check(page, `${label}-signup-guest`);
  await page.getByRole("button", { name: "Sign up", exact: true }).click();
  await page.getByText("Use at least 8 characters").waitFor();
  await check(page, `${label}-signup-guest-validation-errors`);

  await page.goto(`${BASE}/register/host`);
  await page.getByRole("heading", { name: "Become a host", level: 1 }).waitFor();
  await check(page, `${label}-signup-host`);
  await context.close();
}

{
  // The real sign-in with the test guest: it must reach the signed-in home page.
  const context = await browser.newContext({ viewport: VIEWPORTS.desktop });
  const page = await context.newPage();
  await page.goto(`${BASE}/login`);
  await page.getByLabel("Email").fill(EMAIL);
  await page.getByLabel("Password").fill(PASSWORD);
  await page.getByRole("button", { name: "Log in", exact: true }).click();
  await page.waitForURL((url) => !url.pathname.startsWith("/login"), { timeout: 15000 });
  results.notes.push(`real sign-in landed on: ${new URL(page.url()).pathname}`);
  await context.close();
}

await browser.close();
writeFileSync(join(OUT, process.env.RESULTS_NAME ?? "results.json"), JSON.stringify(results, null, 2));
console.log("done");
