/** US-52 profile, listing, cancellation and operations flows using real local APIs. */
import assert from "node:assert/strict";
import { createRequire } from "node:module";
import { mkdir, readFile, writeFile } from "node:fs/promises";
import { isAbsolute, relative, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import { chromium } from "playwright-core";
const base = process.env.BASE_URL ?? "http://127.0.0.1:5173", out = process.env.EVIDENCE_DIR;
assert.ok(["localhost", "127.0.0.1"].includes(new URL(base).hostname));
assert.ok(out && isAbsolute(out) && relative(fileURLToPath(new URL("../../", import.meta.url)), resolve(out)).startsWith(".."), "Evidence must be outside the repo");
const creds = JSON.parse(await readFile(process.env.CREDS, "utf8"));
await mkdir(out, { recursive: true });
const axe = createRequire(import.meta.url).resolve("axe-core/axe.min.js");
const browser = await chromium.launch({ executablePath: process.env.CHROME_PATH ?? "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome", headless: true });
const results = [];
async function focused(target) { assert.ok(await target.evaluate(el => el === document.activeElement), "Expected focus on this control"); }
async function activate(page, target) {
  for (let i = 0; i < 120; i++) {
    if (await target.evaluate(el => el === document.activeElement)) { await page.keyboard.press("Enter"); return; }
    await page.keyboard.press("Tab");
  }
  assert.fail("Control cannot be reached with Tab");
}
async function scan(page, record, state) {
  await page.evaluate(() => document.fonts.ready);
  await page.evaluate(() => new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve))));
  if (!await page.evaluate(() => !!window.axe)) await page.addScriptTag({ path: axe });
  const audit = await page.evaluate(async () => {
    const result = await window.axe.run(document);
    return { violations: result.violations.map(v => ({ id: v.id, nodes: v.nodes.map(n => ({ target: n.target, summary: n.failureSummary })) })), overflow: document.documentElement.scrollWidth - innerWidth };
  });
  record.scans.push({ state, ...audit });
  await page.screenshot({ path: `${out}/${record.name}-${state}.png`, fullPage: true });
  assert.equal(audit.overflow, 0, "No horizontal page overflow");
  assert.deepEqual(audit.violations, [], "No axe violations");
}
try {
  for (const width of [375, 768, 1280]) for (const label of ["account-guest", "account-host", "listing-new", "listing-edit", "cancel-pending", "cancel-confirmed", "platform", "trace"]) {
    const name = `${label}-${width}`;
    if (process.env.AUDIT_MATCH && !name.includes(process.env.AUDIT_MATCH)) continue;
    const role = label.includes("host") || label.startsWith("listing") || label === "platform" ? "host" : "guest";
    const context = await browser.newContext({ viewport: { width, height: 900 }, reducedMotion: "reduce" });
    await context.addInitScript(session => sessionStorage.setItem("airbnb-prototype.session", JSON.stringify(session)), { token: creds[role].token, expiresAt: Date.now() + 3600000, user: { id: creds[role].id, role } });
    const page = await context.newPage(), record = { name, width, role, status: "PASS", scans: [], errors: [] };
    page.setDefaultTimeout(15000);
    page.on("pageerror", e => record.errors.push(e.message));
    page.on("response", r => { if (r.status() >= 400) record.errors.push(`HTTP ${r.status()} ${new URL(r.url()).pathname}`); });
    try {
      const path = label.startsWith("account") ? "/account" : label.startsWith("listing") ? "/host" : label.startsWith("cancel") ? `/trips/${creds.reservations[label === "cancel-pending" ? "pending" : "upcoming"]}` : `/ops/${label}`;
      await page.goto(base + path);
      await page.getByRole("heading", { level: 1 }).waitFor();
      await page.waitForLoadState("networkidle");
      await scan(page, record, "initial");
      if (label.startsWith("account")) {
        await activate(page, page.getByRole("button", { name: "Edit profile", exact: true }));
        const input = page.getByRole("textbox", { name: role === "guest" ? "First name" : "Name", exact: true });
        await focused(input);
        await page.keyboard.press("Meta+A"); await page.keyboard.press("Backspace");
        await activate(page, page.getByRole("button", { name: "Save profile", exact: true }));
        await focused(input);
        await scan(page, record, "invalid");
        await activate(page, page.getByRole("button", { name: "Cancel", exact: true }));
        await focused(page.getByRole("button", { name: "Edit profile", exact: true }));
        if (role === "guest") {
          await activate(page, page.getByRole("button", { name: "Delete account", exact: true }));
          await focused(page.getByRole("button", { name: "Keep my account", exact: true }));
          await scan(page, record, "delete-confirmation");
          await activate(page, page.getByRole("button", { name: "Keep my account", exact: true }));
          await focused(page.getByRole("button", { name: "Delete account", exact: true }));
        }
      } else if (label.startsWith("listing")) {
        if (label === "listing-new") {
          await activate(page, page.getByRole("button", { name: "Add a listing", exact: true }));
          await page.getByRole("heading", { level: 1, name: "New listing" }).waitFor();
          await focused(page.getByRole("textbox", { name: "Title", exact: true }));
          await scan(page, record, "new");
          await activate(page, page.getByRole("button", { name: "Create listing", exact: true }));
        } else {
          await activate(page, page.getByRole("button", { name: /^Manage listing:/ }).first());
          await activate(page, page.getByRole("button", { name: "Details", exact: true }));
          await page.getByRole("heading", { name: "Listing details", exact: true }).waitFor();
          await scan(page, record, "edit");
          await activate(page, page.getByRole("button", { name: "Delete listing", exact: true }));
          await focused(page.getByRole("button", { name: "Keep listing", exact: true }));
          await scan(page, record, "delete-confirmation");
          await activate(page, page.getByRole("button", { name: "Keep listing", exact: true }));
          await focused(page.getByRole("button", { name: "Delete listing", exact: true }));
          await page.getByRole("textbox", { name: "Title", exact: true }).fill("");
          await activate(page, page.getByRole("button", { name: "Save changes", exact: true }));
        }
        await focused(page.getByRole("textbox", { name: "Title", exact: true }));
        await scan(page, record, "invalid");
      } else if (label.startsWith("cancel")) {
        const trigger = page.getByRole("button", { name: label === "cancel-pending" ? "Cancel request" : "Cancel stay", exact: true });
        await activate(page, trigger);
        await focused(page.getByLabel("Reason (optional)"));
        await page.keyboard.type("Accessibility check: retained booking");
        await scan(page, record, "confirmation");
        await activate(page, page.getByRole("button", { name: "Keep it", exact: true }));
        await focused(trigger);
      } else if (label === "trace") {
        await activate(page, page.getByRole("button", { name: "Show trace", exact: true }));
        await focused(page.getByRole("textbox", { name: "Trace ID", exact: true }));
        await scan(page, record, "invalid");
        await page.keyboard.type(`us52-missing-trace-${width}`);
        await page.keyboard.press("Enter");
        await page.getByRole("heading", { level: 2, name: "Nothing recorded for this trace" }).waitFor();
        await scan(page, record, "empty-result");
      } else {
        await page.getByLabel("Time window").selectOption("240");
        await page.waitForLoadState("networkidle");
        await scan(page, record, "period");
      }
      assert.deepEqual(record.errors, []);
    } catch (e) { record.status = "FAIL"; record.failure = e.message; console.error(name, e.message); }
    results.push(record); console.log(`${record.status}: ${name}`);
    await writeFile(`${out}/results.json`, JSON.stringify({ source: "real local APIs; existing fixtures; no persistent mutations; missing trace intentionally empty", results }, null, 2));
    await context.close();
  }
} finally { await browser.close(); }
assert.ok(results.length);
process.exitCode = results.some(r => r.status === "FAIL") ? 1 : 0;
