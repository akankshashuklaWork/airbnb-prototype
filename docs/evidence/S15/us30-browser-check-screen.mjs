import { chromium } from "playwright-core";
import { execSync, exec } from "node:child_process";
import { promisify } from "node:util";
const run = promisify(exec);
const [S, out] = process.argv.slice(2);
const browser = await chromium.launch({ executablePath: "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome", headless: true });
const log = (...a) => console.log(...a);
const root = "/Users/ritchit/Desktop/Agentic AI Project /airbnb-prototype";
const mk = (sub, role) => execSync(`cd "${root}" && .venv/bin/python -W ignore -c "import jwt,time,sys;print(jwt.encode({'sub':sys.argv[1],'role':sys.argv[2],'exp':int(time.time())+1800},'change-me-dev-only',algorithm='HS256'))" ${sub} ${role} 2>/dev/null`).toString().trim();
const session = (token, id, role) => ({ token, expiresAt: Date.now() + 1800000, user: { id, role } });
const guest = mk("guest-demo", "guest"), host = mk("host-demo", "host");
const text = (p, sel) => p.locator(sel).innerText().then((t) => t.replace(/\s+/g, " ").trim());
const over = (p) => p.evaluate(() => document.documentElement.scrollWidth > window.innerWidth);

for (const [label, vp, touch] of [["desktop 1280", { width: 1280, height: 900 }, false], ["phone 390", { width: 390, height: 844 }, true]]) {
  const ctx = await browser.newContext({ viewport: vp, isMobile: touch, hasTouch: touch });
  await ctx.addInitScript((s) => sessionStorage.setItem("airbnb-prototype.session", JSON.stringify(s)), session(guest, "guest-demo", "guest"));
  const page = await ctx.newPage();
  const tag = label.startsWith("desktop") ? "desktop" : "phone";
  log(`\n=== ${label} ===`);
  await page.goto("http://localhost:5173/assistant");
  log("form page: heading =", await text(page, "h1"), "| overflow:", await over(page));
  await page.screenshot({ path: `${out}/us30-${tag}-form.png`, fullPage: false });
  await page.getByLabel("Your request").fill("short");
  await page.getByRole("button", { name: "Ask the agents" }).click();
  log("too short ->", await text(page, "[role=alert]"));
  await page.getByLabel("Your request").fill("Two nights in San Jose for two, under $250, parking and a kitchen, rating 4.5+");
  await page.getByRole("button", { name: "Ask the agents" }).click();
  await page.waitForURL(/\/assistant\/task-/);
  const id = page.url().split("/").pop();
  log("asked -> went to", new URL(page.url()).pathname);
  await page.locator("main p[role=status]").waitFor();
  log("right after asking:", await text(page, "main p[role=status]"), "| agents waiting:", await page.getByText("Waiting", { exact: true }).count());
  const trace = execSync(`cd "${root}" && .venv/bin/python -W ignore -c "import pymongo;print(pymongo.MongoClient('mongodb://127.0.0.1:27018')['us30'].ai_tasks.find_one({'task_id':'${id}'})['trace_id'])"`).toString().trim();
  const seen = [];
  const watcher = (async () => { for (let i = 0; i < 60; i++) { const t = `${await text(page, "main p[role=status]")} [${await page.locator("#r0-h ~ ul > li").count()} opinions, ${await page.locator("#r1-h ~ ul > li").count()} challenges, ${await page.locator("#r2-h ~ ul > li").count()} votes]`; if (seen.at(-1) !== t) seen.push(t); await page.waitForTimeout(300); } })();
  await run(`cd "${root}" && PYTHONPATH=shared/event-contracts/src:shared/platform/src .venv/bin/python ${S}/debate4.py ${id} ${trace}`); // not execSync: the page must keep being watched meanwhile
  await watcher;
  log("status line over time:", seen.join("  >  "));
  log("agents:", await page.locator("#agents-h ~ ul > li").evaluateAll((l) => l.map((x) => x.innerText.replace(/\s+/g, " "))));
  log("chips:", await page.locator("#req-h ~ ul > li").allInnerTexts());
  log("opinions:", (await page.locator("#r0-h ~ ul > li").allInnerTexts()).map((t) => t.replace(/\s+/g, " ")));
  log("challenges:", (await page.locator("#r1-h ~ ul > li").allInnerTexts()).map((t) => t.replace(/\s+/g, " ")));
  log("votes:", (await page.locator("#r2-h ~ ul > li").allInnerTexts()).map((t) => t.replace(/\s+/g, " ")));
  log("raw codes on screen:", /DISAGREEMENT|ABSTAIN|SWITCH|IN_DEBATE|AWAITING_APPROVAL|COMPLETED_|RESOLVED_BY_RULE/.test(await page.locator("main").innerText()), "| sideways overflow:", await over(page));
  await page.screenshot({ path: `${out}/us30-${tag}-debate.png`, fullPage: true });
  await page.reload();
  await page.getByText("Round 3: votes").waitFor();
  await page.waitForTimeout(1200);
  log("after a refresh the whole debate is back:", (await page.locator("#r0-h ~ ul > li").count()), "opinions,", (await page.locator("#r1-h ~ ul > li").count()), "challenges,", (await page.locator("#r2-h ~ ul > li").count()), "votes | status:", await text(page, "main p[role=status]"));
  if (tag === "desktop") {
    await page.goto("http://localhost:5173/assistant/task-nope");
    await page.getByRole("heading", { name: "We can't find that request" }).waitFor();
    log("unknown task ->", await text(page, "main h3"), "/", await text(page, "main p"));
  }
  await ctx.close();
}
const hctx = await browser.newContext({ viewport: { width: 1280, height: 800 } });
await hctx.addInitScript((s) => sessionStorage.setItem("airbnb-prototype.session", JSON.stringify(s)), session(host, "host-demo", "host"));
const hp = await hctx.newPage();
await hp.goto("http://localhost:5173/assistant");
log("\nhost opens /assistant ->", await text(hp, "main h3"));
await browser.close();
