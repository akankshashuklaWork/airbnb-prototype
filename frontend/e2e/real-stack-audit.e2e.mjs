/**
 * Real-stack audit of the guest dashboard (US-46) and the inbox (US-48): the pages are loaded in real Chrome against
 * the REAL services (no mocked API), with a seeded guest, host, listings, reservations, saved stay, conversations,
 * review and recommendation. Needs the stack running and a creds file written by scripts/seed_audit_data.py.
 *
 *   BASE_URL=http://127.0.0.1:5173 CREDS=/tmp/audit/creds.json SHOTS=/tmp/audit/shots node e2e/real-stack-audit.e2e.mjs
 */
import assert from "node:assert/strict";
import { createRequire } from "node:module";
import { mkdir, readFile } from "node:fs/promises";
import { chromium } from "playwright-core";

const require = createRequire(import.meta.url);
const base = process.env.BASE_URL ?? "http://127.0.0.1:5173";
assert.ok(["localhost", "127.0.0.1"].includes(new URL(base).hostname), "local only");
const creds = JSON.parse(await readFile(process.env.CREDS ?? "/tmp/audit/creds.json", "utf8"));
const shots = process.env.SHOTS;
if (shots) await mkdir(shots, { recursive: true });
const browser = await chromium.launch({ executablePath: process.env.CHROME_PATH ?? "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome", headless: true });
const findings = [];
const note = (message) => { findings.push(message); console.log(`FINDING: ${message}`); };

async function visit(role, path, width, label, ready) {
  const account = creds[role];
  const context = await browser.newContext({ viewport: { width, height: width < 700 ? 800 : 900 }, reducedMotion: "reduce" });
  await context.addInitScript((session) => sessionStorage.setItem("airbnb-prototype.session", JSON.stringify(session)), {
    token: account.token, expiresAt: Date.now() + 3600000, user: { id: account.id, role },
  });
  const page = await context.newPage();
  const problems = [];
  page.on("pageerror", (error) => problems.push(`page error: ${error.message}`));
  // Font files: a dev server started from a git worktree whose node_modules is a symlink cannot serve them (HTTP 403); that is the
  // test setup, not the app, so those responses and the console line they cause are ignored. A bare "Failed to load resource" line
  // is ignored only when a font or favicon response failed in the same page.
  let setupNoise = false;
  page.on("response", (response) => {
    const url = response.url();
    if (response.status() >= 400 && (url.includes("favicon") || url.includes("/@fontsource/"))) { setupNoise = true; return; }
    if (response.status() >= 400) problems.push(`HTTP ${response.status()} ${new URL(url).pathname}`);
  });
  page.on("console", (message) => {
    if (message.type() !== "error") return;
    if (setupNoise && /Failed to load resource/.test(message.text())) return;
    problems.push(`console: ${message.text().slice(0, 160)}`);
  });
  await page.goto(base + path, { waitUntil: "domcontentloaded" });
  if (ready) await ready(page);
  await page.waitForLoadState("networkidle").catch(() => {});
  await page.waitForTimeout(600);
  const overflow = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
  await page.addScriptTag({ path: require.resolve("axe-core/axe.min.js") });
  const violations = await page.evaluate(async () => (await window.axe.run(document.querySelector("main") ?? document.body)).violations
    .map((v) => ({ id: v.id, impact: v.impact, nodes: v.nodes.length, sample: v.nodes[0]?.target?.join(" ").slice(0, 100) })));
  if (shots) await page.screenshot({ path: `${shots}/${label}-${width}.png`, fullPage: true });
  const text = await page.evaluate(() => document.querySelector("main")?.innerText ?? "");
  console.log(`${overflow <= 0 && !violations.length && !problems.length ? "ok" : "CHECK"}: ${label} @${width}: overflow ${overflow}px, axe ${violations.length} violation(s), ${problems.length} problem(s)`);
  for (const v of violations) note(`${label} @${width}: axe ${v.id} (${v.impact}) x${v.nodes} e.g. ${v.sample}`);
  for (const p of [...new Set(problems)]) note(`${label} @${width}: ${p}`);
  if (overflow > 0) note(`${label} @${width}: horizontal overflow ${overflow}px`);
  return { page, context, text };
}

const dashboardReady = async (page) => { await page.getByRole("heading", { name: "Guest dashboard" }).waitFor(); await page.waitForFunction(() => !document.querySelector('[role="status"][aria-label^="Loading"]'), null, { timeout: 15000 }).catch(() => {}); };
const out = {};
for (const width of [375, 768, 1280]) {
  const { context, text } = await visit("guest", "/dashboard", width, "dashboard", dashboardReady);
  out[`dashboard-${width}`] = text;
  await context.close();
}
const inboxReady = async (page) => { await page.getByRole("heading", { name: /messages|inbox/i }).first().waitFor({ timeout: 15000 }).catch(() => {}); };
for (const width of [375, 768, 1280]) {
  const { context, text } = await visit("guest", "/messages", width, "inbox-guest", inboxReady);
  out[`inbox-${width}`] = text;
  await context.close();
}
for (const width of [375, 1280]) {
  const { context, text } = await visit("guest", `/messages/${creds.threads[0]}`, width, "conversation-guest", async (page) => { await page.getByText("Is early check-in possible").waitFor({ timeout: 15000 }); });
  out[`conversation-${width}`] = text;
  await context.close();
}
for (const width of [375, 1280]) {
  const { context, text } = await visit("host", `/messages/${creds.threads[0]}`, width, "conversation-host", async (page) => { await page.getByRole("log", { name: "Conversation history" }).getByText("Great, thank you!").waitFor({ timeout: 15000 }); });
  out[`host-conversation-${width}`] = text;
  await context.close();
}
// Live delivery through the REAL gateway: the guest has the conversation open, the host sends through the real messaging API, and the
// message must appear without a reload, with the conversation's unread state handled by the real service.
{
  const { page, context } = await visit("guest", `/messages/${creds.threads[0]}`, 1280, "live-conversation-guest", async (p) => { await p.getByRole("log", { name: "Conversation history" }).getByText("Great, thank you!").waitFor({ timeout: 15000 }); });
  const live = await page.getByText("Live updates interrupted").count();
  if (live) note("live-conversation-guest: the page says live updates are interrupted although the gateway is running");
  const text = `Live check ${Date.now()}`;
  const started = Date.now();
  const sent = await fetch("http://127.0.0.1:8004/messages/send", { method: "POST", headers: { "content-type": "application/json", Authorization: `Bearer ${creds.host.token}` }, body: JSON.stringify({ thread_id: creds.threads[0], message_text: text, client_message_id: `live-${started}` }) });
  assert.equal(sent.status, 201);
  const arrived = await page.getByRole("log", { name: "Conversation history" }).getByText(text).waitFor({ timeout: 8000 }).then(() => Date.now() - started).catch(() => null);
  console.log(arrived === null ? "CHECK: live-delivery: the host's message did NOT appear within 8 s" : `ok: live-delivery: the host's message appeared in the open conversation after ${arrived} ms, no reload`);
  if (arrived === null) note("live delivery: a message sent by the host did not appear in the guest's open conversation within 8 s");
  await context.close();
}
await browser.close();
if (process.env.DUMP) console.log(JSON.stringify(out, null, 1));
console.log(`\n${findings.length} finding(s)`);
