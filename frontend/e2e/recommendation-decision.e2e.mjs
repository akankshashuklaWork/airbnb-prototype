// US-50 browser check of the recommendation decision card (/assistant/:taskId) at 3 widths, with an axe scan.
//   from frontend/:  BASE_URL=http://127.0.0.1:5173 node e2e/recommendation-decision.e2e.mjs <screenshot folder>
// Needs only the Vite dev server: EVERYTHING the page talks to is a controlled stand-in made in the browser (the debate stream
// and the approve/reject routes), because the real debate agents and chair are not built yet. So this proves the page, not the backend.
import assert from "node:assert/strict";
import { createRequire } from "node:module";
import { chromium } from "playwright-core";

const base = process.env.BASE_URL ?? "http://127.0.0.1:5173";
const out = process.argv[2];
assert.ok(out, "give a folder for the screenshots");
const axeSource = createRequire(import.meta.url).resolve("axe-core/axe.min.js");
const TASK = "task-e2e-us50";
const at = (s) => new Date(Date.UTC(2026, 10, 24, 12, 0, s)).toISOString();
let seq = 0;
const msg = (event_type, s, payload) => ({
  seq: ++seq, type: event_type === "ai.results.final" ? "final" : event_type === "ai.results.explained" ? "explained" : "debate_message",
  event_type, agent: "x", timestamp: at(s), payload,
});
const change = (state, s) => ({ type: "state_change", state, at: at(s) });
const debate = () => [
  change("WAITING", 0), change("IN_DEBATE", 2),
  msg("ai.requests.parsed", 1, { requirements: { city: "San Jose", guests: 2, amenities: ["parking", "kitchen"] } }),
  msg("debate.round.0.opinion", 3, { agent: "matcher", top1: "property-0002", confidence: 0.82, reasons: ["cheap", "has parking"], ranking: [{ property_id: "property-0002", score: 0.82 }, { property_id: "property-0001", score: 0.7 }] }),
  msg("debate.round.0.opinion", 4, { agent: "risk", top1: "property-0002", confidence: 0.6, reasons: ["safer host"] }),
  msg("debate.round.2.vote", 8, { agent: "matcher", vote: "KEEP", chosen_property_id: "property-0002", reason: "best fit" }),
  msg("debate.round.2.vote", 9, { agent: "auditor", vote: "ABSTAIN", reason: "not enough evidence" }),
  msg("ai.results.final", 11, { recommended_property_id: "property-0002", runner_up_property_id: "property-0001", confidence: 0.7, outcome: "RESOLVED_BY_RULE", rationale: ["safer host"], risks: ["pricier"], dissent: [{ agent: "matcher", reason: "preferred the cheaper one" }], missing_agents: [], limitations: [] }),
  msg("ai.results.explained", 12, { explanation_text: "We picked the safer place.", evidence_facts: [{ fact: "Host cancels 12% of stays", source_ref: "x" }] }),
  change("AWAITING_APPROVAL", 12),
];

const browser = await chromium.launch({ executablePath: "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome", headless: true });
const results = [];
const ok = (name, detail = "") => { results.push(name); console.log(`ok: ${name}${detail ? ` (${detail})` : ""}`); };
const headerFindings = new Set();

async function axe(page, label) {
  await page.addScriptTag({ path: axeSource });
  const result = await page.evaluate(() => window.axe.run(document, { runOnly: { type: "tag", values: ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa"] } })
    .then((r) => ({ passes: r.passes.length, incomplete: r.incomplete.length,
      violations: r.violations.map((v) => ({ id: v.id, impact: v.impact, nodes: v.nodes.map((n) => ({ target: n.target.join(" "), inHeader: !!document.querySelector(n.target[0])?.closest("header") })) })) })));
  const own = [], shared = [];
  for (const v of result.violations) {
    const mine = v.nodes.filter((n) => !n.inHeader), theirs = v.nodes.filter((n) => n.inHeader);
    if (mine.length) own.push(`${v.id} (${v.impact}) x${mine.length}: ${mine[0].target}`);
    if (theirs.length) shared.push(`${v.id} (${v.impact}) x${theirs.length}: ${theirs[0].target}`);
  }
  for (const f of shared) if (!headerFindings.has(f)) { headerFindings.add(f); console.log(`FOUND in the shared header (US-42, not this page): ${f}`); }
  assert.deepEqual(own, [], `axe violations on ${label}`);
  ok(`axe: no WCAG 2 A/AA violations in the page content on ${label}`, `${result.passes} rules passed, ${result.incomplete} need a human look`);
}

async function open(browserContext, { failFirstApprove = false } = {}) {
  const page = await browserContext.newPage();
  const problems = [], posts = [];
  page.on("pageerror", (e) => problems.push(`pageerror: ${e.message}`));
  page.on("console", (m) => {
    const where = m.location().url;
    if (m.type() !== "error" || where.endsWith("/favicon.ico") || where.includes("/node_modules/@fontsource/")) return;
    if (failFirstApprove && where.endsWith("/approve") && m.text().includes("ERR_CONNECTION_RESET")) return; // the dropped connection this run asks for
    problems.push(`console: ${m.text()} ${where}`);
  });
  // the app-wide live-update socket (realtime gateway) is not part of this page: accept it and stay silent
  await page.routeWebSocket(/\/ws\?/, () => {});
  let socket;
  await page.routeWebSocket(/\/ai\/tasks\/.*\/stream/, (ws) => { socket = ws; for (const frame of debate()) ws.send(JSON.stringify(frame)); });
  await page.route(/\/ai\/tasks\/[^/]+$/, route => route.fulfill({ contentType: "application/json", body: JSON.stringify({ data: {
    trace_id: "trace-us52-controlled", state: "AWAITING_APPROVAL", plan: { plan_id: "plan-us52-controlled", status: "DONE", steps: [
      { step_id: 1, name: "Find suitable stays", agent: "matcher", expected_output: "Ranked stays", status: "DONE" },
    ] },
  } }) }));
  let approveCalls = 0;
  await page.route(/\/ai\/tasks\/[^/]+\/(approve|reject)$/, async (route) => {
    const request = route.request();
    posts.push({ path: new URL(request.url()).pathname, key: request.headers()["idempotency-key"], body: request.postDataJSON() });
    if (failFirstApprove && request.url().endsWith("/approve") && approveCalls++ === 0) return route.abort("connectionreset");
    await route.fulfill({ contentType: "application/json", body: JSON.stringify({ data: { approval_id: "approval-1", decision: request.url().endsWith("/reject") ? "REJECTED" : "APPROVED_AS_IS" } }) });
  });
  await page.goto(`${base}/assistant/${TASK}`);
  return { page, problems, posts, push: (frame) => socket.send(JSON.stringify(frame)) };
}

for (const [label, width, height] of [["mobile", 375, 812], ["tablet", 768, 1024], ["desktop", 1280, 800]]) {
  console.log(`\n== ${label} ${width}x${height}`);
  const context = await browser.newContext({ viewport: { width, height } });
  await context.addInitScript(() => sessionStorage.setItem("airbnb-prototype.session", JSON.stringify({ token: "tok", expiresAt: Date.now() + 3600000, user: { id: "guest-1", role: "guest" } })));
  const { page, problems, posts, push } = await open(context, { failFirstApprove: label === "desktop" });

  await page.getByRole("heading", { name: "Your decision" }).waitFor();
  await page.getByRole("heading", { name: "How the assistant planned this" }).waitFor();
  await page.getByText("Find suitable stays", { exact: false }).waitFor();
  for (const name of ["Approve recommendation", "Edit recommendation", "Reject recommendation"]) await page.getByRole("button", { name }).waitFor();
  ok(`${label}: the decision card offers Approve, Edit and Reject`);
  await page.getByText("We picked the safer place.").waitFor();
  await page.getByText("Host cancels 12% of stays").waitFor();
  ok(`${label}: the explanation and the measured evidence are both shown`);
  const overflow = await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
  assert.ok(overflow <= 0, `horizontal overflow ${overflow}px`);
  ok(`${label}: no horizontal page scroll`);
  await page.getByRole("heading", { name: "Your decision" }).scrollIntoViewIfNeeded();
  await page.screenshot({ path: `${out}/us50-${label}-card.png` });
  await axe(page, `${label} card`);

  // reject needs a category and a written reason, and sends nothing until it has both
  await page.getByRole("button", { name: "Reject recommendation" }).click();
  await page.getByRole("button", { name: "Submit rejection" }).click();
  await page.getByText("Choose a reason category.").waitFor();
  await page.getByLabel("Reason category").selectOption({ index: 1 });
  await page.getByRole("button", { name: "Submit rejection" }).click();
  await page.getByText("Enter a reason for rejecting this recommendation.").waitFor();
  assert.equal(posts.length, 0);
  ok(`${label}: reject without a category or a reason is refused and nothing is sent`);
  await page.screenshot({ path: `${out}/us50-${label}-reject.png` });
  await axe(page, `${label} reject form`);
  await page.getByRole("button", { name: "Cancel" }).click();

  // approve: one request with an Idempotency-Key and an empty body; the streamed approval then removes the card
  await page.getByRole("button", { name: "Approve recommendation" }).click();
  await page.waitForTimeout(400);
  if (label === "desktop") {
    // the first approve is dropped by the "network": the page offers a retry that reuses the exact key and body
    await page.getByRole("button", { name: /Retry decision/ }).waitFor();
    assert.equal(posts.length, 1);
    await page.getByRole("button", { name: /Retry decision/ }).click();
    await page.waitForTimeout(400);
    assert.equal(posts.length, 2);
    assert.ok(posts[0].key && posts[0].key === posts[1].key, `keys ${posts[0].key} / ${posts[1].key}`);
    assert.deepEqual(posts[0].body ?? {}, posts[1].body ?? {});
    ok(`${label}: after a dropped connection the retry sends the same Idempotency-Key and body`, `key ${posts[0].key.slice(0, 8)}...`);
  } else {
    assert.equal(posts.length, 1);
    assert.ok(posts[0].key, "no Idempotency-Key header");
    assert.ok(posts[0].path.endsWith("/approve"));
    ok(`${label}: approve sends one request to /approve with an Idempotency-Key`, `key ${posts[0].key.slice(0, 8)}...`);
  }
  push(msg("ai.results.approval", 20, { decision: "APPROVED_AS_IS" }));
  push(change("COMPLETED", 20));
  await page.getByRole("heading", { name: "Your decision" }).waitFor({ state: "detached" });
  ok(`${label}: the streamed approval closes the decision card`);

  assert.deepEqual(problems, [], `browser errors: ${problems.join(" | ")}`);
  ok(`${label}: no console or page errors`);
  await context.close();
}
await browser.close();
console.log(`\n${results.length} checks passed; ${headerFindings.size} shared-header finding(s) reported above`);
