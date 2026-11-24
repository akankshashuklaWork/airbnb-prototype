import { chromium } from "playwright-core";
const out = process.argv[2];
const browser = await chromium.launch({ executablePath: "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome", headless: true });
const log = (...a) => console.log(...a);
const open = async (w, h, role, touch = false) => {
  const ctx = await browser.newContext({ viewport: { width: w, height: h }, isMobile: touch, hasTouch: touch, deviceScaleFactor: touch ? 2 : 1 });
  if (role) await ctx.addInitScript((r) => sessionStorage.setItem("airbnb-prototype.session", JSON.stringify({ token: "t", expiresAt: Date.now() + 600000, user: { id: `${r}-1`, role: r } })), role);
  const page = await ctx.newPage();
  await page.goto("http://localhost:5173/");
  return [ctx, page];
};
const H = (p) => p.locator("header").evaluate((e) => Math.round(e.getBoundingClientRect().height));
const over = (p) => p.evaluate(() => document.documentElement.scrollWidth > window.innerWidth);

// ---- guest on a phone
let [ctx, page] = await open(390, 844, "guest", true);
log("guest, 390x844: header height", await H(page), "px (was 185 px at 375 before the menu) | sideways overflow:", await over(page));
const tabs = page.getByRole("navigation", { name: "Tabs" });
const tb = await tabs.boundingBox();
log("tab bar: tabs =", await tabs.getByRole("link").allInnerTexts(), `| sits at the bottom edge: bottom=${Math.round(tb.y + tb.height)} of 844 | tab height ${Math.round(tb.height)}px`);
log("tab bar: current tab marked:", await tabs.getByRole("link", { name: "Explore" }).getAttribute("aria-current"));
const small = await tabs.getByRole("link").evaluateAll((els) => els.map((e) => Math.round(e.getBoundingClientRect().height)));
log("tab touch heights:", small);
await page.screenshot({ path: `${out}/us42-guest-phone.png` });
await tabs.getByRole("link", { name: "Trips" }).tap();
log("tap Trips ->", new URL(page.url()).pathname, "| marked:", await tabs.getByRole("link", { name: "Trips" }).getAttribute("aria-current"), "| page says:", await page.getByRole("heading", { level: 1 }).innerText(), "/", await page.getByText(/arrives with/).innerText());
const footerVisible = await page.evaluate(() => { window.scrollTo(0, document.body.scrollHeight); const f = document.querySelector("footer").getBoundingClientRect(), n = document.querySelector('nav[aria-label="Tabs"]').getBoundingClientRect(); return f.bottom <= n.top + 1; });
log("scrolled to the end: footer is not hidden behind the tab bar:", footerVisible);
await page.getByRole("button", { name: "Account menu" }).tap();
const menu = page.locator("#account-menu");
log("menu on a phone:", await menu.getByRole("link").allInnerTexts(), "+ Log out:", await menu.getByRole("button", { name: "Log out" }).isVisible());
const mb = await menu.boundingBox();
log(`menu is on screen: right edge ${Math.round(mb.x + mb.width)} of 390, left ${Math.round(mb.x)}`);
await page.screenshot({ path: `${out}/us42-guest-menu.png` });
await page.keyboard.press("Escape");
log("Esc closed the menu, focus back on the button:", (await page.locator("#account-menu").count()) === 0, await page.evaluate(() => document.activeElement?.getAttribute("aria-label")));
await page.getByRole("button", { name: "Account menu" }).tap();
await menu.getByRole("button", { name: "Log out" }).tap();
await page.waitForSelector("text=Log in");
log("Log out from the menu: header now shows", await page.locator("header nav").innerText().then((t) => t.replace(/\s+/g, " ")), "| tab bar gone:", (await page.getByRole("navigation", { name: "Tabs" }).count()) === 0);
await ctx.close();

// ---- host on a phone
[ctx, page] = await open(375, 667, "host", true);
log("host, 375px: header height", await H(page), "px | tab bar present:", (await page.getByRole("navigation", { name: "Tabs" }).count()) > 0, "| overflow:", await over(page));
await page.getByRole("button", { name: "Account menu" }).tap();
log("host menu:", await page.locator("#account-menu").getByRole("link").allInnerTexts());
await ctx.close();

// ---- desktop 1280: guest and host
for (const role of ["guest", "host"]) {
  [ctx, page] = await open(1280, 800, role);
  log(`${role}, 1280px: header height ${await H(page)} px | header links:`, await page.locator("header nav").getByRole("link").allInnerTexts(), "| tab bar visible:", await page.getByRole("navigation", { name: "Tabs" }).isVisible().catch(() => false));
  await page.getByRole("button", { name: "Account menu" }).click();
  log(`  menu items:`, await page.locator("#account-menu").getByRole("link").evaluateAll((a) => a.filter((x) => x.getBoundingClientRect().height > 0).map((x) => x.textContent)));
  if (role === "guest") await page.screenshot({ path: `${out}/us42-guest-desktop-menu.png`, clip: { x: 0, y: 0, width: 1280, height: 420 } });
  await ctx.close();
}
// ---- 1023 vs 1024: tab bar shows below lg and not from lg
for (const w of [1023, 1024]) {
  [ctx, page] = await open(w, 768, "guest");
  log(`${w}px guest: tab bar visible = ${await page.getByRole("navigation", { name: "Tabs" }).isVisible()} | search = ${(await page.getByRole("search").isVisible()) ? "segmented" : "compact"} | overflow ${await over(page)} | header ${await H(page)}px`);
  await ctx.close();
}
// ---- live dot: a real WebSocket gateway stand-in that pushes one message to the signed-in user
{
  const c = await browser.newContext({ viewport: { width: 390, height: 844 }, isMobile: true, hasTouch: true });
  await c.addInitScript(() => sessionStorage.setItem("airbnb-prototype.session", JSON.stringify({ token: "t", expiresAt: Date.now() + 600000, user: { id: "guest-1", role: "guest" } })));
  const p = await c.newPage();
  let push;
  await p.routeWebSocket(/8008/, (ws) => { push = () => ws.send(JSON.stringify({ type: "message.new", channel: "user:guest-1", data: {} })); });
  await p.goto("http://localhost:5173/");
  await p.waitForTimeout(500);
  log("live dot: before any push, dot shown =", (await p.getByTestId("unseen-dot").count()) > 0);
  push();
  await p.getByTestId("unseen-dot").waitFor();
  log("a pushed 'new message' shows the dot; the button now says:", await p.getByRole("button", { name: /Account menu/ }).getAttribute("aria-label"));
  const toast = await p.getByTestId("toast").boundingBox();
  const bar = await p.getByRole("navigation", { name: "Tabs" }).boundingBox();
  log(`toast "${(await p.getByTestId("toast").innerText()).split("\n")[0]}" sits above the tab bar: toast bottom ${Math.round(toast.y + toast.height)} <= bar top ${Math.round(bar.y)}:`, toast.y + toast.height <= bar.y + 1);
  await p.screenshot({ path: `${out}/us42-live-dot.png`, clip: { x: 0, y: 0, width: 390, height: 120 } });
  await p.getByRole("button", { name: /Account menu/ }).tap();
  log("opening the menu clears the dot:", (await p.getByTestId("unseen-dot").count()) === 0);
  await c.close();
}
