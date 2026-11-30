// Browser run of the AI assistant pages against the real local app (frontend dev server + running services).
// Run from the repository root:  TEST_EMAIL=... TEST_PASSWORD=... node docs/evidence/ui/assistant/run-assistant-evidence.mjs
// The guest is a throwaway account created through /register/guest; credentials are never printed or committed.
// It makes ONE real request to the AI service and never approves or rejects it. SKIP_REAL=1 skips that request.
import { createRequire } from "node:module";
import { mkdirSync, writeFileSync } from "node:fs";
import { join } from "node:path";

const ROOT = process.env.REPO_ROOT ?? process.cwd();
const require = createRequire(`${ROOT}/frontend/package.json`);
const { chromium } = require("playwright-core");
const AXE = require.resolve("axe-core/axe.min.js");
const OUT = join(ROOT, "docs/evidence/ui/assistant");
mkdirSync(OUT, { recursive: true });
const EMAIL = process.env.TEST_EMAIL, PASSWORD = process.env.TEST_PASSWORD;
if (!EMAIL || !PASSWORD) throw new Error("Set TEST_EMAIL and TEST_PASSWORD");

const BASE = "http://localhost:5173";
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
    return { whole: pick(await window.axe.run(document)), main: pick(await window.axe.run(document.querySelector("main"))) };
  });
  await page.screenshot({ path: join(OUT, `${name}.png`), fullPage: true });
  results.checks.push({ name, horizontal_overflow: overflow, axe_main_violations: axe.main, axe_whole_page_violations: axe.whole });
  console.log(`${name}: overflow=${overflow} axe(main)=${axe.main.length} axe(page)=${axe.whole.length}`);
}

for (const [label, size] of Object.entries(VIEWPORTS)) {
  const context = await browser.newContext({ viewport: size });
  const page = await context.newPage();
  await login(page);
  await page.goto(`${BASE}/assistant`);
  await page.getByRole("heading", { name: "Assistant", level: 1 }).waitFor();
  await check(page, `${label}-request`);
  const example = page.getByRole("group", { name: "Example requests" }).getByRole("button").first();
  const exampleText = (await example.innerText()).trim();
  await example.click();
  const filled = (await page.getByLabel("Your request").inputValue()) === exampleText;
  results.notes.push(`${label}: clicking the first example fills the box = ${filled}`);
  await check(page, `${label}-request-example-filled`);
  await context.close();
}

if (!process.env.SKIP_REAL) {
  const context = await browser.newContext({ viewport: VIEWPORTS.desktop });
  const page = await context.newPage();
  await login(page);
  await page.goto(`${BASE}/assistant`);
  await page.getByRole("group", { name: "Example requests" }).getByRole("button").first().click();
  await page.getByRole("button", { name: "Ask the agents" }).click();
  await page.waitForURL(/\/assistant\/[^/]+$/, { timeout: 20000 });
  results.notes.push(`real task page: ${new URL(page.url()).pathname}`);
  const verdict = await page.getByRole("heading", { name: "The recommendation" }).waitFor({ timeout: 90000 }).then(() => true, () => false);
  await page.waitForTimeout(3000);
  results.notes.push(`recommendation card appeared within 90 s = ${verdict}`);
  results.notes.push(`page text: ${(await page.locator("main").innerText()).replace(/\s+/g, " ").slice(0, 400)}`);
  for (const [label, size] of Object.entries(VIEWPORTS)) {
    await page.setViewportSize(size);
    await page.waitForTimeout(400);
    await check(page, `${label}-debate`);
  }
  await context.close();
}

await browser.close();
writeFileSync(join(OUT, process.env.RESULTS_NAME ?? "results.json"), JSON.stringify(results, null, 2));
console.log("done");
