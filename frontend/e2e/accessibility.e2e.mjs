/** US-52: real local APIs, whole-page axe and keyboard journeys at 375/768/1280.
 * CREDS uses scripts/seed_audit_data.py's guest/host/property/thread/reservation shape.
 * EVIDENCE_DIR must be outside the repository. AUDIT_MATCH optionally narrows case names.
 */
import assert from "node:assert/strict";
import { createRequire } from "node:module";
import { mkdir, readFile, writeFile } from "node:fs/promises";
import { isAbsolute, relative, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import { chromium } from "playwright-core";

const base = process.env.BASE_URL ?? "http://127.0.0.1:5173";
assert.ok(["localhost", "127.0.0.1"].includes(new URL(base).hostname), "local test fixtures only");
const out = process.env.EVIDENCE_DIR;
const repo = fileURLToPath(new URL("../../", import.meta.url));
assert.ok(out && isAbsolute(out) && relative(repo, resolve(out)).startsWith(".."), "Set EVIDENCE_DIR outside the repository");
const creds = JSON.parse(await readFile(process.env.CREDS, "utf8"));
assert.ok(creds.guest?.token && creds.host?.token && creds.properties?.length && creds.threads?.length && creds.reservations?.pending, "Seed guest, host, listing, conversation and reservation fixtures first");
await mkdir(out, { recursive: true });
const axeSource = createRequire(import.meta.url).resolve("axe-core/axe.min.js");
const browser = await chromium.launch({ executablePath: process.env.CHROME_PATH ?? "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome", headless: true });
const results = [];
const widths = [375, 768, 1280];
const property = creds.properties[1] ?? creds.properties[0];
const trip = `?check_in=2099-06-01&check_out=2099-06-04&guests=2`;

async function tabTo(page, target) {
  for (let n = 0; n < 100; n++) {
    if (await target.evaluate(el => el === document.activeElement)) {
      assert.ok(await target.evaluate(el => {
        const r = el.getBoundingClientRect(), hit = document.elementFromPoint(r.x + r.width / 2, r.y + r.height / 2);
        return r.width > 0 && r.height > 0 && (el === hit || el.contains(hit));
      }), "keyboard focus must be visible, not covered by a fixed bar");
      return;
    }
    await page.keyboard.press("Tab");
  }
  assert.fail("Control could not be reached with Tab");
}

async function scan(page, name, record) {
  await page.evaluate(() => document.fonts.ready);
  await page.evaluate(() => new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve))));
  if (!(await page.evaluate(() => !!window.axe))) await page.addScriptTag({ path: axeSource });
  const audit = await page.evaluate(async () => {
    const pick = list => list.map(v => ({ id: v.id, impact: v.impact, nodes: v.nodes.map(n => ({ target: n.target, summary: n.failureSummary })) }));
    const result = await window.axe.run(document);
    return { violations: pick(result.violations), incomplete: pick(result.incomplete), overflow: document.documentElement.scrollWidth - innerWidth };
  });
  record.scans.push({ name, ...audit });
  await page.screenshot({ path: `${out}/${name}.png`, fullPage: true });
  assert.ok(audit.overflow <= 0, `${name}: ${audit.overflow}px horizontal overflow`);
  assert.deepEqual(audit.violations, [], `${name}: axe violations`);
}

const routes = [
  ["home", null, "/", "Explore stays"],
  ["login", null, "/login", "Log in"],
  ["register-guest", null, "/register/guest", "Create your guest account"],
  ["register-host", null, "/register/host", "Become a host"],
  ["property", null, `/property/${property}`, null],
  ["reviews", null, `/property/${property}/reviews`, null],
  ["dashboard", "guest", "/dashboard", "Guest dashboard"],
  ["account-guest", "guest", "/account", "Your account"],
  ["account-host", "host", "/account", "Your account"],
  ["trips", "guest", "/trips", "Trips and waitlists"],
  ["saved", "guest", "/saved", "Saved"],
  ["booking", "guest", `/book/${property}${trip}`, "Review your trip"],
  ["reservation", "guest", `/trips/${creds.reservations.pending}`, null],
  ["host", "host", "/host", "Your listings"],
  ["assistant", "guest", "/assistant", "Assistant"],
  ...(creds.ai_task ? [["task-waiting", "guest", `/assistant/${creds.ai_task}`, "Your request"]] : []),
  ...["guest", "host"].flatMap(role => [
    [`inbox-${role}`, role, "/messages", "Messages"],
    [`new-message-${role}`, role, "/messages/new", "New conversation"],
    [`conversation-${role}`, role, `/messages/${creds.threads[0]}`, "Messages"],
    [`ai-dashboard-${role}`, role, "/ops/ai", "AI debates"],
  ]),
];

try {
  for (const width of widths) for (const [label, role, path, heading] of routes) {
    const name = `${label}-${width}`;
    if (process.env.AUDIT_MATCH && !name.includes(process.env.AUDIT_MATCH)) continue;
    const context = await browser.newContext({ viewport: { width, height: 900 }, reducedMotion: "reduce" });
    if (role) await context.addInitScript(session => sessionStorage.setItem("airbnb-prototype.session", JSON.stringify(session)), {
      token: creds[role].token, expiresAt: Date.now() + 3600000, user: { id: creds[role].id, role },
    });
    const page = await context.newPage();
    page.setDefaultTimeout(15000);
    const record = { name, path, width, role, scans: [], errors: [], status: "PASS" };
    page.on("pageerror", error => record.errors.push(error.message));
    page.on("response", response => { if (response.status() >= 400) record.errors.push(`HTTP ${response.status()} ${new URL(response.url()).pathname}`); });
    try {
      await page.goto(base + path);
      await page.getByRole("heading", { level: 1, ...(heading ? { name: heading, exact: true } : {}) }).waitFor();
      await page.waitForLoadState("networkidle");
      await scan(page, name, record);

      if (label === "home") {
        await page.keyboard.press("Tab");
        assert.equal(await page.getByRole("link", { name: "Skip to main content" }).evaluate(el => el === document.activeElement), true);
        await page.keyboard.press("Enter");
        assert.equal(await page.locator("main").evaluate(el => el === document.activeElement), true);
        await tabTo(page, page.getByRole("button", { name: "Filters", exact: true }));
        await page.keyboard.press("Enter");
        const dialog = page.getByRole("dialog", { name: "Filters", exact: true });
        await dialog.waitFor();
        for (let n = 0; n < 40; n++) {
          await page.keyboard.press("Tab");
          assert.ok(await dialog.evaluate(el => el.contains(document.activeElement)), "filter focus remains inside");
        }
        await scan(page, `${name}-filters`, record);
        await page.keyboard.press("Escape");
        assert.equal(await page.getByRole("button", { name: "Filters", exact: true }).evaluate(el => el === document.activeElement), true);
      } else if (label === "login" || label.startsWith("register-")) {
        await tabTo(page, page.getByRole("button", { name: label === "login" ? "Log in" : "Sign up", exact: true }));
        await page.keyboard.press("Enter");
        await page.getByRole("alert").first().waitFor();
        assert.equal(await page.locator('main input[aria-invalid="true"]').first().evaluate(el => el === document.activeElement), true, "validation focuses the first invalid field");
        await scan(page, `${name}-invalid`, record);
      } else if (label === "booking") {
        for (let step = 0; step < 2; step++) {
          await tabTo(page, page.getByRole("button", { name: "Continue", exact: true }));
          await page.keyboard.press("Enter");
          if (step === 0) await page.getByLabel("Message to your host (optional)").waitFor();
        }
        assert.equal(await page.getByRole("heading", { name: "Confirm and request" }).evaluate(el => el === document.activeElement), true);
        await tabTo(page, page.getByRole("button", { name: "Request to book", exact: true }));
        await scan(page, `${name}-confirm`, record); // no reservation submitted here
      } else if (label === "host") {
        await tabTo(page, page.getByRole("button", { name: /^Manage listing:/ }).first());
        await page.keyboard.press("Enter");
        await page.getByRole("navigation", { name: "Listing management" }).waitFor();
        await scan(page, `${name}-reservations`, record);
        await tabTo(page, page.getByRole("button", { name: "Calendar", exact: true }));
        await page.keyboard.press("Enter");
        await page.getByRole("table", { name: "Nightly availability" }).waitFor();
        await scan(page, `${name}-calendar`, record);
      } else if (label === "assistant") {
        await tabTo(page, page.getByRole("button", { name: "Ask the agents" }));
        await page.keyboard.press("Enter");
        await page.getByRole("alert").waitFor();
        assert.equal(await page.getByLabel("Your request").evaluate(el => el === document.activeElement), true, "request validation focuses the text field");
        await tabTo(page, page.getByRole("group", { name: "Example requests" }).getByRole("button").first());
        await page.keyboard.press("Enter");
        assert.ok((await page.getByLabel("Your request").inputValue()).length > 10);
        assert.equal(await page.getByLabel("Your request").evaluate(el => el === document.activeElement), true);
        await scan(page, `${name}-example`, record);
      } else if (label.startsWith("account-")) {
        await tabTo(page, page.getByRole("button", { name: "Log out", exact: true }));
        await page.keyboard.press("Enter");
        await page.getByRole("heading", { name: "Log in", exact: true }).waitFor();
      } else if (label.startsWith("new-message-")) {
        await tabTo(page, page.getByLabel(role === "guest" ? "City (optional)" : "Guest name"));
        await page.keyboard.type(`US52-no-matches-${Date.now()}`);
        const searched = page.waitForResponse(r => r.url().endsWith(role === "guest" ? "/properties/search" : "/guests/search"));
        await page.keyboard.press("Enter");
        assert.equal((await searched).status(), 200);
        await page.getByText(role === "guest" ? "No places found. Try another city." : "No guests found. Try another name.").waitFor();
        await scan(page, `${name}-empty`, record);
      } else if (label.startsWith("inbox-")) {
        await tabTo(page, page.locator(`a[href="/messages/${creds.threads[0]}"]`).first());
        await page.keyboard.press("Enter");
        await page.getByRole("log", { name: "Conversation history" }).waitFor();
      } else if (label.startsWith("conversation-")) {
        const composer = page.getByLabel("Your message");
        await composer.waitFor();
        await tabTo(page, composer);
        const message = `US52 keyboard check ${role} ${width} ${Date.now()}`;
        await page.keyboard.type(message);
        await tabTo(page, page.getByRole("button", { name: "Send message", exact: true }));
        const sent = page.waitForResponse(r => r.url().endsWith("/messages/send") && r.request().method() === "POST");
        await page.keyboard.press("Enter");
        assert.equal((await sent).status(), 201);
        await page.getByRole("log").getByText(message, { exact: true }).waitFor();
        await scan(page, `${name}-sent`, record);
      } else if (label.startsWith("ai-dashboard-")) {
        const period = page.getByLabel("Period");
        await tabTo(page, period);
        const changed = page.waitForResponse(r => /\/analytics\/ai\?days=30$/.test(r.url()));
        // Native select popup keys need a headed-browser check on macOS Chrome.
        await period.selectOption("30");
        assert.equal((await changed).status(), 200);
        assert.equal(await period.inputValue(), "30");
        await page.waitForLoadState("networkidle");
        await scan(page, `${name}-period`, record);
      }
      assert.deepEqual(record.errors, [], "no runtime or HTTP errors");
    } catch (error) {
      record.status = "FAIL";
      record.failure = error.message;
      record.focus = await page.evaluate(() => {
        const el = document.activeElement, r = el.getBoundingClientRect();
        return { tag: el.tagName, label: el.getAttribute("aria-label"), rect: r.toJSON(), coveringTag: document.elementFromPoint(r.x + r.width / 2, r.y + r.height / 2)?.tagName };
      }).catch(() => null);
      await page.screenshot({ path: `${out}/${name}-failure.png`, fullPage: true }).catch(() => {});
      console.error(`${name}: ${error.message}`);
    } finally {
      results.push(record);
      console.log(`${record.status}: ${name}`);
      await context.close();
      await writeFile(`${out}/results.json`, JSON.stringify({ filter: process.env.AUDIT_MATCH ?? null, results }, null, 2));
    }
  }
} finally { await browser.close(); }
assert.ok(results.length, "No audit cases selected");
process.exitCode = results.some(r => r.status === "FAIL") ? 1 : 0;
