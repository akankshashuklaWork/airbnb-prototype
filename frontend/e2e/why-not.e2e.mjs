// "Why not another property?" panel on the recommendation card (/assistant/:taskId) at 3 widths, with an axe scan.
//   from frontend/:  BASE_URL=http://127.0.0.1:5173 node e2e/why-not.e2e.mjs <screenshot folder>
// Needs only the Vite dev server. The debate stream and the why-not route are controlled stand-ins made in the browser, so this
// proves the page, not the backend (the route itself is checked against real stored debates in docs/evidence/E2/us32/).
import assert from "node:assert/strict";
import { createRequire } from "node:module";
import { chromium } from "playwright-core";

const base = process.env.BASE_URL ?? "http://127.0.0.1:5173";
const out = process.argv[2];
assert.ok(out, "give a folder for the screenshots");
const axeSource = createRequire(import.meta.url).resolve("axe-core/axe.min.js");
const TASK = "task-e2e-why-not";
const at = (s) => new Date(Date.UTC(2026, 10, 30, 12, 0, s)).toISOString();
let seq = 0;
const msg = (event_type, s, payload) => ({
  seq: ++seq, type: event_type === "ai.results.final" ? "final" : event_type === "ai.results.explained" ? "explained" : "debate_message",
  event_type, agent: "x", timestamp: at(s), payload,
});
const change = (state, s) => ({ type: "state_change", state, at: at(s) });
const rank = (...ids) => ids.map((id, i) => ({ property_id: id, score: 0.9 - i * 0.1 }));
const debate = () => [
  change("WAITING", 0), change("IN_DEBATE", 2),
  msg("ai.requests.parsed", 1, { requirements: { city: "San Jose", guests: 2, amenities: ["parking", "kitchen"] } }),
  msg("debate.round.0.opinion", 3, { agent: "matcher", top1: "property-0002", confidence: 0.82, reasons: ["cheap"], ranking: rank("property-0002", "property-0001", "property-0003") }),
  msg("debate.round.0.opinion", 4, { agent: "risk", top1: "property-0002", confidence: 0.6, reasons: ["safer host"], ranking: rank("property-0002", "property-0003", "property-0001") }),
  msg("ai.results.final", 11, { recommended_property_id: "property-0002", runner_up_property_id: "property-0001", confidence: 0.7, outcome: "CONSENSUS", rationale: ["safer host"], risks: [], dissent: [], limitations: [] }),
  msg("ai.results.explained", 12, { explanation_text: "We picked the safer place.", evidence_facts: [{ fact: "Host cancels 12% of stays", source_ref: "x" }] }),
  change("AWAITING_APPROVAL", 12),
];
const OUTSCORED = {
  property_id: "property-0001", status: "OUTSCORED", rank: 2, decision_rule_applied: "A strict majority (2 of 2 non-abstaining votes) selected property-0002.",
  scores: { this: 0.545455, winner: 0.583333, gap: 0.037878, ranked_count: 3 },
  factor_deltas: [
    { agent: "matcher", factor: "price_fit", this: 0.286364, winner: 0.35, delta: -0.063636 },
    { agent: "risk", factor: "repeated_host_cancellations", this: 0, winner: 0.2, delta: -0.2 },
    { agent: "value", factor: "amenity_extras", this: 0.15, winner: 0, delta: 0.15 },
  ],
  flipping_change: { needed_change: "lower the nightly price from $110.00 to $74.00", new_rank: 1 }, changes_tested: [{}],
  constraints: [], availability: { checked: null, available: null }, measured_evidence: [],
  explanation_text: "property-0001 ranked 2 of 3. It scored 0.04 lower than property-0002.",
};
const EXCLUDED = {
  property_id: "property-0003", status: "EXCLUDED_BY_SEARCH", rank: null, scores: null, factor_deltas: [], flipping_change: null, changes_tested: [],
  constraints: [{ constraint: "guests", requested: 2, property_value: 1 }], availability: { checked: true, available: true },
  measured_evidence: [{ measure: "guests", requested: 2, value: 1, source: "stored request and listing facts" }],
  explanation_text: "property-0003 was not considered because it sleeps 1 and you asked for 2 guests.",
};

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
  for (const f of shared) if (!headerFindings.has(f)) { headerFindings.add(f); console.log(`FOUND in the shared header (not this page): ${f}`); }
  assert.deepEqual(own, [], `axe violations on ${label}`);
  ok(`axe: no WCAG 2 A/AA violations in the page content on ${label}`, `${result.passes} rules passed, ${result.incomplete} need a human look`);
}

for (const [label, width, height] of [["mobile", 375, 812], ["tablet", 768, 1024], ["desktop", 1280, 800]]) {
  console.log(`\n== ${label} ${width}x${height}`);
  seq = 0;
  const context = await browser.newContext({ viewport: { width, height } });
  await context.addInitScript(() => sessionStorage.setItem("airbnb-prototype.session", JSON.stringify({ token: "tok", expiresAt: Date.now() + 3600000, user: { id: "guest-1", role: "guest" } })));
  const page = await context.newPage();
  const problems = [], asked = [];
  page.on("pageerror", (e) => problems.push(`pageerror: ${e.message}`));
  page.on("console", (m) => {
    const where = m.location().url;
    if (m.type() !== "error" || where.endsWith("/favicon.ico") || where.includes("/node_modules/@fontsource/")) return;
    problems.push(`console: ${m.text()} ${where}`);
  });
  await page.routeWebSocket(/\/ws\?/, () => {});
  await page.routeWebSocket(/\/ai\/tasks\/.*\/stream/, (ws) => { for (const frame of debate()) ws.send(JSON.stringify(frame)); });
  await page.route(/\/ai\/tasks\/[^/]+$/, (route) => route.fulfill({ contentType: "application/json", body: JSON.stringify({ data: {
    trace_id: "trace-why-not-controlled", state: "AWAITING_APPROVAL", plan: { plan_id: "plan-why-not-controlled", status: "DONE", steps: [{ step_id: 1, name: "Find suitable stays", agent: "matcher", expected_output: "Ranked stays", status: "DONE" }] },
  } }) }));
  await page.route(/\/ai\/tasks\/[^/]+\/why-not\/[^/]+$/, async (route) => {
    const id = decodeURIComponent(route.request().url().split("/").pop());
    asked.push(id);
    if (id === "property-0001") return route.fulfill({ contentType: "application/json", body: JSON.stringify({ data: OUTSCORED }) });
    if (id === "property-0003") return route.fulfill({ contentType: "application/json", body: JSON.stringify({ data: EXCLUDED }) });
    return route.fulfill({ status: 404, contentType: "application/json", body: JSON.stringify({ error: { code: "PROPERTY_NOT_FOUND", message: "x" } }) });
  });
  await page.goto(`${base}/assistant/${TASK}`);

  await page.getByRole("heading", { name: "Why not another property?" }).waitFor();
  const buttons = await page.getByRole("button", { name: /^Why not property-/ }).allTextContents();
  assert.deepEqual(buttons, ["Why not property-0001?", "Why not property-0003?"]);
  ok(`${label}: the panel offers the runner-up and the other ranked property, not the recommendation`);

  await page.getByRole("button", { name: "Why not property-0001?" }).click();
  await page.getByText("It scored lower than the recommendation.").waitFor();
  await page.getByText(/lower the nightly price from \$110\.00 to \$74\.00 \(it would rank 1\)/).waitFor();
  const rows = await page.getByRole("region", { name: "Measured comparison" }).getByRole("row").count();
  assert.equal(rows, 4); // header plus the three factors that differ
  assert.deepEqual(asked, ["property-0001"]);
  ok(`${label}: an outscored property shows its rank, the factors that differ and the change that would put it first`);
  const overflow = await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
  assert.ok(overflow <= 0, `horizontal overflow ${overflow}px`);
  ok(`${label}: no horizontal page scroll`);
  await page.getByRole("heading", { name: "Why not another property?" }).scrollIntoViewIfNeeded();
  await page.screenshot({ path: `${out}/why-not-${label}-outscored.png` });
  await axe(page, `${label} outscored result`);

  await page.getByRole("button", { name: "Why not property-0003?" }).click();
  await page.getByText("The search left it out because it does not fit what you asked for.").waitFor();
  await page.getByText("Does not meet “guests”: you asked for 2, it has 1.").waitFor();
  assert.equal(await page.getByText("It scored lower than the recommendation.").count(), 0);
  ok(`${label}: a property the search left out names the limit it did not meet`);
  await page.getByRole("heading", { name: "Why not another property?" }).scrollIntoViewIfNeeded();
  await page.screenshot({ path: `${out}/why-not-${label}-excluded.png` });
  await axe(page, `${label} excluded result`);

  assert.deepEqual(problems, [], `browser errors: ${problems.join(" | ")}`);
  ok(`${label}: no console or page errors`);
  await context.close();
}
await browser.close();
console.log(`\n${results.length} checks passed; ${headerFindings.size} shared-header finding(s) reported above`);
