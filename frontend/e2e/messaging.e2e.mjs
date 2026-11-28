/** Real local guest/host flow and event-to-visible-UI latency. See messaging-service/README.md. */
import assert from "node:assert/strict";
import { mkdir, readFile, writeFile } from "node:fs/promises";
import { fileURLToPath } from "node:url";
import { chromium } from "playwright-core";

const base = process.env.BASE_URL ?? "http://127.0.0.1:5174";
assert.ok(["localhost", "127.0.0.1"].includes(new URL(base).hostname), "This fixture-creating test is local only");
const out = process.env.EVIDENCE_DIR;
assert.ok(out, "Set EVIDENCE_DIR to an empty folder. accounts.json (demo passwords) is written there and is git-ignored; copy only the other files into docs/evidence/S10/");
await mkdir(out, { recursive: true });
const checkNames = [], samples = [], captures = [], errors = [];
const check = async (name, run) => { await run(); checkNames.push(name); console.log(`ok: ${name}`); };
async function api(path, body, token, status = 200) {
  const response = await fetch(base + path, { method: "POST", headers: { "Content-Type": "application/json", ...(token ? { Authorization: `Bearer ${token}` } : {}) }, body: JSON.stringify(body) });
  assert.equal(response.status, status, `${path}: expected ${status}, received ${response.status}`);
  return (await response.json()).data;
}
let fixture;
try { fixture = JSON.parse(await readFile(`${out}/accounts.json`, "utf8")); } catch { /* first run */ }
if (!fixture) {
  const id = crypto.randomUUID().slice(0, 8);
  // Names are unique per run: a second run on the same local databases must not meet the first run's accounts.
  fixture = { accounts: {}, names: { guest: `Maya Rao${id}`, host: `Dev Patel ${id}` } };
  for (const [key, role, profile] of [["guest", "guest", { first_name: "Maya", last_name: `Rao${id}` }], ["host", "host", { name: `Dev Patel ${id}` }], ["outsider", "guest", { first_name: "Ravi", last_name: "Sen" }]]) {
    const account = { email: `${key}.${id}@example.test`, password: `Demo-${crypto.randomUUID()}`, role };
    await api(`/${role}s/create`, { ...profile, email: account.email, password: account.password }, undefined, 201);
    fixture.accounts[key] = account;
  }
}
for (const account of Object.values(fixture.accounts)) {
  const login = await api("/auth/login", { email: account.email, password: account.password, role: account.role });
  account.session = { token: login.token, expiresAt: Date.now() + login.expires_in * 1000, user: login.user };
}
const guest = fixture.accounts.guest.session, host = fixture.accounts.host.session, outsider = fixture.accounts.outsider.session;
if (!fixture.property) fixture.property = await api("/properties/create", { title: `Willow courtyard studio ${crypto.randomUUID().slice(0, 6)}` /* unique per run: a fixed title makes a second run on the same databases ambiguous */, description: "Generated local messaging demo listing.", property_type: "APARTMENT", address_line: "12 Willow Lane", city: "Mountain View", state: "CA", capacity: 2, bedrooms: 1, bathrooms: 1, nightly_price: "125.00", amenities: ["wifi", "kitchen"] }, host.token, 201);
await writeFile(`${out}/accounts.json`, JSON.stringify(fixture, null, 2), { mode: 0o600 });
const browser = await chromium.launch({ executablePath: process.env.CHROME_PATH ?? "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome", headless: true });
async function pageFor(session, viewport = { width: 1280, height: 900 }) {
  const context = await browser.newContext({ viewport });
  await context.addInitScript(session => {
    sessionStorage.setItem("airbnb-prototype.session", JSON.stringify(session));
    window.__messageSockets = [];
    const Native = window.WebSocket;
    window.WebSocket = class extends Native {
      constructor(...args) { super(...args); window.__messageSockets.push(this); }
    };
  }, session);
  const page = await context.newPage();
  page.on("pageerror", error => errors.push(error.message));
  return page;
}
const g = await pageFor(guest), h = await pageFor(host), stranger = await pageFor(outsider, { width: 375, height: 812 });
const sendUi = async (page, text) => {
  await page.getByLabel("Your message").fill(text);
  const received = page.waitForResponse(response => response.url().endsWith("/messages/send") && response.request().method() === "POST");
  await page.getByRole("button", { name: "Send message", exact: true }).click();
  const response = await received;
  assert.equal(response.status(), 201);
  return (await response.json()).data;
};
const historyText = (page, text) => page.getByRole("log", { name: "Conversation history" }).getByText(text, { exact: true });
async function capture(page, name) {
  await page.evaluate(() => window.scrollTo(0, 0));
  assert.equal(await page.evaluate(() => document.documentElement.scrollWidth > innerWidth), false, name + ": horizontal overflow");
  await page.addScriptTag({ path: fileURLToPath(new URL("../node_modules/axe-core/axe.min.js", import.meta.url)) });
  const violations = await page.evaluate(async () => (await window.axe.run(document, { runOnly: { type: "tag", values: ["wcag2a", "wcag2aa", "wcag21aa"] } })).violations);
  await writeFile(`${out}/${name}-axe.json`, JSON.stringify(violations, null, 2));
  const path = `${out}/${name}.png`;
  await page.screenshot({ path, fullPage: true });
  captures.push({ name, path, axeViolations: violations.length, overflow: false });
}
try {
  if (process.env.LAYOUT_ONLY !== "1") {
  await check("empty inbox offers a way to start", async () => {
    await stranger.goto(base + "/messages");
    await stranger.getByText("No conversations yet").waitFor();
  });
  await check("guest opens a conversation from a real listing", async () => {
    await g.goto(base + "/messages/new");
    await g.getByLabel("City (optional)").fill("Mountain View");
    await g.getByRole("main").getByRole("button", { name: "Search", exact: true }).click();
    const row = g.getByRole("listitem").filter({ has: g.getByRole("heading", { name: fixture.property.title, exact: true }) });
    await row.getByRole("button", { name: "Message host" }).click();
    await g.waitForURL(/\/messages\/thread-/);
    fixture.threadId = new URL(g.url()).pathname.split("/").pop();
    await g.getByRole("heading", { name: fixture.names.host, exact: true }).waitFor();
    await g.getByText("Messages update live", { exact: true }).waitFor();
  });
  const hello = `Hello! Could we arrive around six? ${Date.now()}`;
  const earlier = `Earlier coordination note ${Date.now()}`;
  await check("host receives an unread message and opens it", async () => {
    await h.goto(base + "/messages");
    await h.getByText("Messages update live", { exact: true }).waitFor();
    await sendUi(g, hello);
    const row = h.getByRole("complementary", { name: "Conversations" }).getByRole("link").filter({ hasText: fixture.property.title });
    await row.getByLabel(/unread messages/).waitFor();
    await row.click();
    await historyText(h, hello).waitFor();
    await h.getByRole("heading", { name: fixture.names.guest, exact: true }).waitFor();
    assert.equal((await api("/threads/get", { thread_id: fixture.threadId }, host.token)).unread_count, 0);
  });
  await check("host reply arrives live and survives a browser refresh", async () => {
    const reply = `Six works well. I'll leave the key at reception. ${Date.now()}`;
    await sendUi(h, reply);
    await historyText(g, reply).waitFor({ timeout: 2000 });
    await g.reload();
    await historyText(g, reply).waitFor();
  });
  await check("nonparticipant cannot read or send", async () => {
    for (const [path, body] of [["/threads/get", { thread_id: fixture.threadId }], ["/messages/list", { thread_id: fixture.threadId }], ["/messages/send", { thread_id: fixture.threadId, message_text: "forbidden" }]]) await api(path, body, outsider.token, 403);
    await stranger.goto(base + `/messages/${fixture.threadId}`);
    await stranger.getByText("You are not part of this conversation").waitFor();
    assert.equal(await stranger.getByLabel("Your message").count(), 0);
  });
  await check("lost send response retries without a duplicate", async () => {
    const text = `Thank you, see you soon. ${Date.now()}`;
    let first = true;
    await g.route("**/messages/send", async route => {
      if (!first) return route.continue();
      first = false;
      const response = await route.fetch();
      assert.equal(response.status(), 201);
      await route.abort("failed");
    });
    await g.getByLabel("Your message").fill(text);
    await g.getByRole("button", { name: "Send message", exact: true }).click();
    await g.getByRole("button", { name: "Retry message" }).click();
    await historyText(g, text).waitFor();
    await g.unroute("**/messages/send");
    assert.equal((await api("/messages/list", { thread_id: fixture.threadId }, guest.token)).filter(m => m.message_text === text).length, 1);
  });
  await check("reconnect catches up a message while keeping the draft", async () => {
    await h.getByLabel("Your message").fill("I will send directions shortly.");
    await h.context().setOffline(true);
    await h.evaluate(() => window.__messageSockets.filter(socket => new URL(socket.url).pathname === "/ws").forEach(socket => socket.close()));
    const missed = `We will bring one suitcase. ${Date.now()}`;
    await sendUi(g, missed);
    await h.context().setOffline(false);
    await historyText(h, missed).waitFor({ timeout: 10000 });
    assert.equal(await h.getByLabel("Your message").inputValue(), "I will send directions shortly.");
    await h.getByLabel("Your message").fill("");
  });
  await check("host starts a conversation with a real guest", async () => {
    await h.goto(base + "/messages/new");
    await h.getByLabel("Guest name").fill(fixture.accounts.guest.email);
    await h.getByRole("main").getByRole("button", { name: "Search", exact: true }).click();
    await h.getByRole("listitem").filter({ hasText: fixture.names.guest }).getByRole("button", { name: "Message guest" }).click();
    await h.waitForURL(/\/messages\/thread-/);
    fixture.latencyThreadId = new URL(h.url()).pathname.split("/").pop();
  });
  await check("50 messages meet the two-second p95 live delivery requirement", async () => {
    await g.goto(base + `/messages/${fixture.latencyThreadId}`);
    await Promise.all([g.getByText("Messages update live", { exact: true }).waitFor(), h.getByText("Messages update live", { exact: true }).waitFor()]);
    await h.getByLabel("Your message").waitFor();
    await sendUi(g, earlier);
    await historyText(h, earlier).waitFor();
    const run = `latency-${Date.now()}-`;
    await h.evaluate(prefix => {
      window.__visibleMessages = {};
      const log = document.querySelector('[role="log"]');
      const observe = () => {
        log.querySelectorAll("li > p:first-child").forEach(element => {
          const text = element.textContent;
          if (text.startsWith(prefix) && !window.__visibleMessages[text]) window.__visibleMessages[text] = Date.now();
        });
      };
      window.__latencyObserver = new MutationObserver(observe);
      window.__latencyObserver.observe(log, { childList: true, subtree: true });
    }, run);
    for (let i = 0; i < 50; i++) {
      const text = run + i;
      const message = await sendUi(g, text);
      await h.waitForFunction(text => window.__visibleMessages[text], text, { timeout: 2500 });
      const visible = await h.evaluate(text => window.__visibleMessages[text], text);
      samples.push({ message_id: message.message_id, event_ts: message.timestamp, visible_ts_ms: visible, latency_ms: visible - Date.parse(message.timestamp) });
    }
    const sorted = samples.map(s => s.latency_ms).sort((a, b) => a - b);
    const stats = { count: 50, p50_ms: sorted[24], p95_ms: sorted[47], max_ms: sorted[49], samples };
    await writeFile(`${out}/latency.json`, JSON.stringify(stats, null, 2));
    console.log(`Live latency: p50=${stats.p50_ms}ms, p95=${stats.p95_ms}ms, max=${stats.max_ms}ms`);
    assert.ok(stats.p95_ms <= 2000, `p95 ${stats.p95_ms}ms exceeds 2000ms`);
    await h.evaluate(() => window.__latencyObserver.disconnect());
  });
  await check("older message history remains readable", async () => {
    await g.reload();
    await g.getByRole("button", { name: "Earlier messages" }).click();
    await historyText(g, earlier).waitFor();
    assert.ok(await g.getByRole("log").locator("li").count() > 50);
  });
  }
  await check("desktop and mobile layouts are accessible without overflow", async () => {
    await g.goto(base + `/messages/${fixture.threadId}`);
    await g.getByRole("log").locator("li").first().waitFor();
    await capture(g, "messages-desktop");
    await h.goto(base + `/messages/${fixture.threadId}`);
    await h.setViewportSize({ width: 375, height: 812 });
    await h.getByRole("link", { name: "Back to messages" }).waitFor();
    assert.equal(await h.getByRole("complementary", { name: "Conversations" }).isVisible(), false);
    await capture(h, "messages-mobile-conversation");
    await h.getByRole("link", { name: "Back to messages" }).click();
    await h.waitForURL(/\/messages$/);
    await h.getByRole("log").waitFor({ state: "detached" });
    await capture(h, "messages-mobile-inbox");
    await stranger.goto(base + "/messages");
    await stranger.getByText("No conversations yet").waitFor();
    await capture(stranger, "messages-mobile-empty");
    await g.goto(base + "/messages/new");
    await g.getByLabel("City (optional)").fill("Mountain View");
    await g.getByRole("main").getByRole("button", { name: "Search", exact: true }).click();
    await g.getByRole("heading", { name: fixture.property.title, exact: true }).waitFor();
    await capture(g, "messages-desktop-new");
    await h.goto(base + "/messages/new");
    await h.getByLabel("Guest name").fill(fixture.names.guest.split(" ")[1]) /* user-service matches the START of a name: use the unique last name */;
    await h.getByRole("main").getByRole("button", { name: "Search", exact: true }).click();
    await h.getByRole("heading", { name: fixture.names.guest, exact: true }).waitFor();
    await capture(h, "messages-mobile-new");
    assert.ok(captures.every(capture => capture.axeViolations === 0), "All messaging layouts must pass accessibility checks");
  });
  assert.deepEqual(errors, [], "No browser runtime errors");
  await writeFile(`${out}/accounts.json`, JSON.stringify(fixture, null, 2), { mode: 0o600 });
  await writeFile(`${out}/${process.env.LAYOUT_ONLY === "1" ? "layout-browser-results" : "browser-results"}.json`, JSON.stringify({ checks: checkNames, captures, runtimeErrors: errors }, null, 2));
  console.log(`${checkNames.length} browser checks passed`);
} finally { await browser.close(); }
