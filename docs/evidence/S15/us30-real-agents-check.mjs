import { createRequire } from "node:module";
import { execSync } from "node:child_process";
import { fileURLToPath } from "node:url";
import path from "node:path";

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "../../..");
const { chromium } = createRequire(path.join(ROOT, "frontend/package.json"))("playwright-core");
const [out] = process.argv.slice(2);
const APP = process.env.APP_URL || "http://localhost:5173";
const MONGO = process.env.MONGO_URL || "mongodb://127.0.0.1:27018";
const REQUEST = process.env.REQUEST || "A stay in San Jose for 2 guests from Jan 12, 2027 to Jan 14, 2027, under $250 a night, with parking and a kitchen, rating 4.5+";
const py = (code) => execSync(`cd "${ROOT}" && .venv/bin/python -W ignore -c "${code}"`).toString().trim();
const token = (sub, role) => py(`import jwt,time;print(jwt.encode({'sub':'${sub}','role':'${role}','exp':int(time.time())+1800},'change-me-dev-only',algorithm='HS256'))`);
const session = (tok, id, role) => ({ token: tok, expiresAt: Date.now() + 1800000, user: { id, role } });
const log = (...a) => console.log(...a);
const text = (p, sel) => p.locator(sel).first().innerText().then((t) => t.replace(/\s+/g, " ").trim());
const items = async (p, h) => (await p.locator(`#${h} ~ ul > li`).allInnerTexts()).map((t) => t.replace(/\s+/g, " "));
const counts = async (p) => `${await p.locator("#r0-h ~ ul > li").count()} opinions, ${await p.locator("#r1-h ~ ul > li").count()} challenges, ${await p.locator("#r2-h ~ ul > li").count()} votes`;
const overflow = (p) => p.evaluate(() => document.documentElement.scrollWidth > window.innerWidth);
const RAW = /DISAGREEMENT|ABSTAIN|SWITCH|KEEP\b|IN_DEBATE|AWAITING_APPROVAL|COMPLETED_|RESOLVED_BY_RULE|property-[0-9a-f]{8}-/;

log(`# US-30 browser check on the REAL agents, ${new Date().toISOString()}`);
log(`# request: ${REQUEST}`);
log(`# app ${APP}; agents: parser (qwen3:8b), matcher, value, risk, auditor, chair, explainer as running processes; no stand-in publisher`);
const browser = await chromium.launch({ executablePath: "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome", headless: true });
const guest = token("guest-us30-real", "guest");
let failures = 0;
const check = (label, ok) => { log(`${ok ? "PASS" : "FAIL"} ${label}`); if (!ok) failures++; };

for (const [label, vp, touch] of [["desktop 1280", { width: 1280, height: 900 }, false], ["phone 390", { width: 390, height: 844 }, true]]) {
  const tag = label.split(" ")[0];
  const ctx = await browser.newContext({ viewport: vp, isMobile: touch, hasTouch: touch });
  await ctx.addInitScript((s) => sessionStorage.setItem("airbnb-prototype.session", JSON.stringify(s)), session(guest, "guest-us30-real", "guest"));
  const page = await ctx.newPage();
  log(`\n=== ${label} ===`);
  await page.goto(`${APP}/assistant`);
  await page.getByLabel("Your request").fill(REQUEST);
  const asked = Date.now();
  await page.getByRole("button", { name: "Ask the agents" }).click();
  await page.waitForURL(/\/assistant\/task-/);
  const taskId = page.url().split("/").pop();
  const traceId = py(`import pymongo;print(pymongo.MongoClient('${MONGO}')['rental_mongo'].ai_tasks.find_one({'task_id':'${taskId}'})['trace_id'])`);
  log("task_id:", taskId, "| trace_id:", traceId);
  const seen = [];
  let verdictAt = null;
  for (let i = 0; i < 300 && !verdictAt; i++) {
    const line = `${await text(page, "main p[role=status]")} [${await counts(page)}]`;
    if (seen.at(-1)?.line !== line) seen.push({ s: ((Date.now() - asked) / 1000).toFixed(1), line });
    if (await page.getByRole("button", { name: "Approve recommendation" }).count()) verdictAt = Date.now();
    else await page.waitForTimeout(300);
  }
  log("what the guest saw, seconds after asking:");
  for (const { s, line } of seen) log(`  ${s}s  ${line}`);
  check("verdict and approval buttons arrived (not just a spinner)", verdictAt !== null);
  const agents = await items(page, "agents-h");
  const opinions = await items(page, "r0-h"), challenges = await items(page, "r1-h"), votes = await items(page, "r2-h");
  log("agents:", agents);
  log("opinions:", opinions);
  log("challenges:", challenges);
  log("votes:", votes);
  check("each analysis agent's opinion is shown", opinions.length >= 3);
  check("at least one challenge is shown", challenges.length >= 1);
  check("votes are shown", votes.length >= 1);
  const shown = async () => (await page.locator("main").innerText()).split("\n").filter((l) => !l.startsWith("Source: ")).join("\n");
  for (let i = 0; i < 20 && RAW.test(await shown()); i++) await page.waitForTimeout(250);
  const leftover = (await shown()).match(new RegExp(`.{0,40}${RAW.source}.{0,20}`));
  check(`no raw codes or raw property ids on screen once names load (evidence source citations excluded)${leftover ? `: ${leftover[0]}` : ""}`, !leftover);
  check("no sideways overflow", !(await overflow(page)));
  await page.screenshot({ path: `${out}/us30-real-${tag}-debate.png`, fullPage: true });
  await page.reload();
  await page.getByText("Round 3: votes").waitFor();
  await page.waitForTimeout(1500);
  check(`after a refresh the debate is rebuilt (${await counts(page)})`, (await page.locator("#r0-h ~ ul > li").count()) === opinions.length);
  if (tag === "desktop") {
    await page.getByRole("button", { name: "Approve recommendation" }).click();
    const next = page.getByRole("link", { name: /View and book this place/ });
    await next.waitFor({ timeout: 15000 });
    log("after approve:", await next.getAttribute("href"));
    check("approve leads to a booking link with dates and guests", /\/property\/.+check_in=.+guests=/.test(await next.getAttribute("href")));
    await page.screenshot({ path: `${out}/us30-real-desktop-approved.png`, fullPage: false });
  }
  await ctx.close();
}
await browser.close();
log(`\nresult: ${failures === 0 ? "all checks passed" : `${failures} check(s) failed`}`);
process.exit(failures ? 1 : 0);
