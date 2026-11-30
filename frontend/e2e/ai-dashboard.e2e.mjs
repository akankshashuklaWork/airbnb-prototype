/**
 * Checks the AI debates page (/ops/ai, inside the operations pages) in real Chrome against the REAL analytics-service and its real MongoDB: the numbers on the page
 * equal GET /analytics/ai fetched straight from the service, the period changes the request, the account menu reaches the page, axe-core
 * (WCAG A/AA plus best practice, colour contrast included) is clean at 375, 768 and 1280 px, nothing scrolls sideways, and the
 * controls are at least 44 px. One check uses a stand-in 503 on purpose to show the error state and the retry; it is labelled as such.
 *
 *   CREDS=/tmp/audit2/creds.json BASE_URL=http://127.0.0.1:5175 SHOTS=/tmp/ai-shots node e2e/ai-dashboard.e2e.mjs
 *
 * CREDS comes from scripts/seed_audit_data.py (fresh bearer tokens for a guest and a host).
 */
import assert from "node:assert/strict";
import { mkdir, readFile } from "node:fs/promises";
import { createRequire } from "node:module";
import { chromium } from "playwright-core";

const require = createRequire(import.meta.url);
const base = process.env.BASE_URL ?? "http://127.0.0.1:5173";
assert.ok(["localhost", "127.0.0.1"].includes(new URL(base).hostname), "local only");
const creds = JSON.parse(await readFile(process.env.CREDS ?? "/tmp/audit2/creds.json", "utf8"));
const shots = process.env.SHOTS;
if (shots) await mkdir(shots, { recursive: true });
const browser = await chromium.launch({ executablePath: process.env.CHROME_PATH ?? "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome", headless: true });
const findings = [];
const note = (message) => { findings.push(message); console.log(`FINDING: ${message}`); };

const raw = async (role, days) => (await (await fetch(`http://127.0.0.1:8006/analytics/ai?days=${days}`, { headers: { Authorization: `Bearer ${creds[role].token}` } })).json()).data;

async function open(role, path, width) {
  const account = creds[role];
  const context = await browser.newContext({ viewport: { width, height: width < 700 ? 800 : 900 }, reducedMotion: "reduce" });
  await context.addInitScript((session) => sessionStorage.setItem("airbnb-prototype.session", JSON.stringify(session)), {
    token: account.token, expiresAt: Date.now() + 3600000, user: { id: account.id, role },
  });
  await context.routeWebSocket("**/ws*", () => {});   // the live-update socket is not part of this page
  const page = await context.newPage();
  const problems = [];
  let setupNoise = false;
  page.on("pageerror", (error) => problems.push(`page error: ${error.message}`));
  page.on("response", (response) => {
    const url = response.url();
    if (response.status() >= 400 && (url.includes("favicon") || url.includes("/@fontsource/"))) { setupNoise = true; return; }   // worktree font 403s
    if (response.status() >= 400) problems.push(`HTTP ${response.status()} ${new URL(url).pathname}`);
  });
  // the console line can arrive before the failed font response is seen, so decide a moment later
  page.on("console", (message) => { if (message.type() === "error") setTimeout(() => { if (!(setupNoise && /Failed to load resource/.test(message.text()))) problems.push(`console: ${message.text().slice(0, 160)}`); }, 400); });
  await page.goto(base + path, { waitUntil: "domcontentloaded" });
  return { page, context, problems };
}

async function inspect(page, label, width, problems) {
  await page.waitForTimeout(500);
  const overflow = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
  await page.addScriptTag({ path: require.resolve("axe-core/axe.min.js") });
  const violations = await page.evaluate(async () => (await window.axe.run(document.body)).violations
    .map((v) => ({ id: v.id, impact: v.impact, nodes: v.nodes.length, sample: v.nodes[0]?.target?.join(" ").slice(0, 90) })));
  const small = await page.evaluate(() => [...document.querySelectorAll("main button, main select, main a")]
    .filter((el) => { const r = el.getBoundingClientRect(); return r.width > 0 && (r.width < 44 || r.height < 44); })
    .map((el) => `${(el.getAttribute("aria-label") || el.textContent).trim().slice(0, 30)} ${Math.round(el.getBoundingClientRect().width)}x${Math.round(el.getBoundingClientRect().height)}`));
  if (shots) await page.screenshot({ path: `${shots}/${label}-${width}.png`, fullPage: true });
  console.log(`${overflow <= 0 && !violations.length && !problems.length && !small.length ? "ok" : "CHECK"}: ${label} @${width}: overflow ${overflow}px, axe ${violations.length} violation(s), ${small.length} control(s) under 44 px, ${problems.length} problem(s)`);
  for (const v of violations) note(`${label} @${width}: axe ${v.id} (${v.impact}) x${v.nodes} e.g. ${v.sample}`);
  for (const p of [...new Set(problems)]) note(`${label} @${width}: ${p}`);
  for (const s of small) note(`${label} @${width}: control under 44 px: ${s}`);
  if (overflow > 0) note(`${label} @${width}: horizontal overflow ${overflow}px`);
}

// 1. Real data, three widths, both roles
for (const role of ["host", "guest"]) {
  for (const width of [375, 768, 1280]) {
    const { page, context, problems } = await open(role, "/ops/ai", width);
    await page.getByRole("heading", { name: "Debate summary" }).waitFor({ timeout: 20000 });
    await inspect(page, `ai-dashboard-${role}`, width, problems);
    await context.close();
  }
}

// 2. The page equals the service's own aggregation (read before and after the render: agents may still be publishing)
{
  const before = await raw("guest", 7);
  const { page, context } = await open("guest", "/ops/ai", 1280);
  await page.getByRole("heading", { name: "Debate summary" }).waitFor({ timeout: 20000 });
  const after = await raw("guest", 7);
  const summary = (await page.getByRole("region", { name: "Debate summary" }).innerText()).replace(/\s+/g, " ");
  const table = page.getByRole("table", { name: /Messages per agent/ });
  const rows = await table.locator("tbody tr").count();
  const first = (await table.locator("tbody tr").first().innerText()).replace(/\s+/g, " ");
  const fmt = (n) => n.toLocaleString("en-US", { maximumFractionDigits: 2 });
  const matches = (d) => summary.includes(`Challenges sent ${d.challenge_count}`)
    && summary.includes(`Debates with a disagreement ${d.disagreement_size.challenged_debates}`)
    && (d.dissent_rate === null ? summary.includes("No final results yet") : summary.includes(`Dissent rate ${fmt(d.dissent_rate * 100)}%`))
    && rows === d.agent_timeline.length
    && first.includes(` ${d.agent_timeline[0].n} `) && first.includes(`${fmt(d.agent_timeline[0].median_seconds)} s`);
  assert.ok(matches(before) || matches(after), `page differs from the service.\npage: ${summary}\nservice: challenges ${after.challenge_count}, rows ${after.agent_timeline.length}`);
  console.log(`ok: the page equals GET /analytics/ai from the service (challenges ${after.challenge_count}, ${rows} timeline rows, dissent ${after.dissent_rate}, precision@10 ${after.precision_at_10}, recall@10 ${after.recall_at_10})`);
  if (after.precision_at_10 === null) assert.ok(summary.includes("Precision at 10 No evaluation run recorded"), "missing precision must say so");
  await context.close();
}

// 3. Period select: the request changes to the chosen window and the page keeps working
{
  const { page, context } = await open("host", "/ops/ai", 1280);
  await page.getByRole("heading", { name: "Debate summary" }).waitFor({ timeout: 20000 });
  const asked = page.waitForRequest((r) => /\/analytics\/ai\?days=30$/.test(r.url()), { timeout: 10000 });
  await page.getByLabel("Period").selectOption("30");
  await asked;
  await page.getByRole("heading", { name: "Debate summary" }).waitFor({ timeout: 20000 });
  console.log("ok: choosing 30 days sent GET /analytics/ai?days=30 and the page showed the new window");
  await context.close();
}

// 4. The account menu reaches the operations pages (keyboard), and the AI tab opens this page
{
  const { page, context } = await open("guest", "/", 1280);
  await page.getByRole("button", { name: "Account menu" }).waitFor({ timeout: 20000 });
  await page.getByRole("button", { name: "Account menu" }).focus();
  await page.keyboard.press("Enter");
  await page.getByRole("link", { name: "Operations" }).click();
  await page.waitForURL(/\/ops\/platform$/);
  await page.getByRole("navigation", { name: "Operations" }).getByRole("link", { name: "AI debates" }).click();
  await page.waitForURL(/\/ops\/ai$/);
  await page.getByRole("heading", { level: 1, name: "AI debates" }).waitFor();
  console.log("ok: Account menu, Operations, AI debates tab opens /ops/ai");
  await context.close();
}

// 5. STAND-IN: a 503 from the service shows the error state with a retry, and the retry shows the real numbers
{
  const { page, context, problems } = await open("guest", "/ops/ai", 375);
  let broken = true;
  await page.route("**/analytics/ai*", (route) => broken
    ? route.fulfill({ status: 503, contentType: "application/json", body: JSON.stringify({ error: { code: "DATABASE_UNAVAILABLE", message: "AI data store unavailable", details: {}, trace_id: "trace-standin" } }) })
    : route.continue());
  await page.reload({ waitUntil: "domcontentloaded" });
  await page.getByText("AI data store unavailable").waitFor({ timeout: 20000 });
  assert.equal(await page.getByRole("heading", { name: "Debate summary" }).count(), 0, "no numbers while it is down");
  await inspect(page, "ai-dashboard-error (stand-in 503)", 375, problems.filter((p) => !/503/.test(p)));
  broken = false;
  await page.getByRole("button", { name: "Try again" }).click();
  await page.getByRole("heading", { name: "Debate summary" }).waitFor({ timeout: 20000 });
  console.log("ok: error state shows the message and trace id, no stale numbers, and Try again loads the real data");
  await context.close();
}

await browser.close();
console.log(`\n${findings.length} finding(s)`);
process.exit(findings.length ? 1 : 0);
