import { createRequire } from "node:module";
import { execSync } from "node:child_process";
import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import path from "node:path";

const HERE = path.dirname(fileURLToPath(import.meta.url));
const ROOT = path.resolve(HERE, "../../../..");
const { chromium } = createRequire(path.join(ROOT, "frontend/package.json"))("playwright-core");
const [checkFile] = process.argv.slice(2);
const APP = process.env.APP_URL || "http://localhost:5173";
const MONGO = process.env.MONGO_URL || "mongodb://127.0.0.1:27018";
const py = (code) => execSync(`cd "${ROOT}" && .venv/bin/python -W ignore -c "${code}"`).toString().trim();
const check = JSON.parse(readFileSync(checkFile, "utf8"));
const browser = await chromium.launch({ executablePath: "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome", headless: true });

for (const s of check.scenarios) {
  const guest = py(`import pymongo;print(pymongo.MongoClient('${MONGO}')['rental_mongo'].ai_tasks.find_one({'task_id':'${s.task_id}'})['guest_id'])`);
  const token = py(`import jwt,time;print(jwt.encode({'sub':'${guest}','role':'guest','exp':int(time.time())+1800},'change-me-dev-only',algorithm='HS256'))`);
  const ctx = await browser.newContext({ viewport: { width: 1280, height: 900 } });
  await ctx.addInitScript((v) => sessionStorage.setItem("airbnb-prototype.session", JSON.stringify(v)), { token, expiresAt: Date.now() + 1800000, user: { id: guest, role: "guest" } });
  const page = await ctx.newPage();
  await page.goto(`${APP}/assistant/${s.task_id}`);
  await page.getByRole("heading", { name: "The recommendation" }).waitFor({ timeout: 30000 });
  await page.waitForTimeout(2500);
  const agents = (await page.locator("#agents-h ~ ul > li").allInnerTexts()).map((t) => t.replace(/\s+/g, " "));
  const outcome = (await page.locator("#verdict-h ~ p").first().innerText()).trim();
  const missing = await page.getByText("Did not answer in time").count();
  const plan = await page.getByText("How the assistant planned this").count();
  console.log(`${s.scenario} | trace ${s.trace_id} | plan shown: ${plan > 0} | outcome: ${outcome} | "Did not answer in time" shown: ${missing > 0}`);
  console.log(`  agents: ${agents.join(" ; ")}`);
  await page.screenshot({ path: path.join(HERE, `${s.scenario}-task-page.png`), fullPage: true });
  if (s.inject_fault) {
    await page.goto(`${APP}/ops/trace/${s.trace_id}`);
    const expected = s.inject_fault.startsWith("invalid") ? "INVALID_OUTPUT" : "LATE_DROPPED";
    await page.getByText(expected).first().waitFor({ timeout: 20000 });
    const row = (await page.getByText(expected).first().locator("xpath=ancestor::tr[1]").innerText().catch(() => expected)).replace(/\s+/g, " ");
    console.log(`  trace explorer shows ${expected}: ${row}`);
    await page.screenshot({ path: path.join(HERE, `${s.scenario}-trace-explorer.png`), fullPage: true });
  }
  await ctx.close();
}
await browser.close();
