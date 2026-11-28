// US-43 real-browser check of the home page at 3 widths against the real property-service (real MySQL data).
//   BASE_URL (default http://127.0.0.1:5173)   node frontend/e2e/home-search.e2e.mjs <screenshot folder>
// Needs: property-service on :8002 and the Vite dev server (frontend/) on :5173. Read-only: it only searches.
import assert from "node:assert/strict";
import { chromium } from "playwright-core";

const base = process.env.BASE_URL ?? "http://127.0.0.1:5173";
const out = process.argv[2];
assert.ok(out, "give a folder for the screenshots");
const browser = await chromium.launch({ executablePath: "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome", headless: true });
const results = [];
const ok = (name, detail = "") => { results.push(name); console.log(`ok: ${name}${detail ? ` (${detail})` : ""}`); };

for (const [label, width, height] of [["mobile", 375, 812], ["tablet", 768, 1024], ["desktop", 1280, 800]]) {
  console.log(`\n== ${label} ${width}x${height}`);
  const ctx = await browser.newContext({ viewport: { width, height } });
  const page = await ctx.newPage();
  const problems = [];
  page.on("pageerror", (e) => problems.push(`pageerror: ${e.message}`));
  // /favicon.ico is a 404 on every page today (the app has no favicon file): not part of this page, so it is ignored by name.
  page.on("console", (m) => { if (m.type() === "error" && !m.location().url.endsWith("/favicon.ico")) problems.push(`console: ${m.text()} ${m.location().url}`); });

  await page.goto(base + "/");
  await page.getByRole("list", { name: "Search results" }).waitFor();
  const cards = await page.getByRole("list", { name: "Search results" }).locator("> li").count();
  assert.ok(cards > 0 && cards <= 20, `cards on page 1: ${cards}`);
  const status = await page.locator("#home-title ~ p[role=status]").innerText();
  ok(`${label}: results load`, `${cards} cards, "${status}"`);

  const overflow = await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
  assert.ok(overflow <= 0, `horizontal overflow ${overflow}px`);
  ok(`${label}: no horizontal page scroll`);
  await page.screenshot({ path: `${out}/us43-${label}-home.png` });

  // category chip -> URL + results
  const chips = page.getByRole("group", { name: "Property categories" }).getByRole("button");
  await chips.nth(1).waitFor();
  const chipName = (await chips.nth(1).innerText()).trim();
  await chips.nth(1).click();
  await page.waitForURL(/property_type=/);
  ok(`${label}: category chip "${chipName}" writes the address`, new URL(page.url()).search);
  await chips.nth(0).click();
  await page.waitForFunction(() => !location.search.includes("property_type"));

  // drawer: focus, filter, sort, apply
  const filters = page.getByRole("button", { name: /^Filters/ });
  await filters.click();
  const dialog = page.getByRole("dialog");
  await dialog.waitFor();
  const closeFocused = await page.evaluate(() => document.activeElement?.getAttribute("aria-label"));
  assert.equal(closeFocused, "Close filters");
  ok(`${label}: drawer opens with focus on "Close filters"`);
  await page.screenshot({ path: `${out}/us43-${label}-drawer.png` });

  await page.keyboard.press("Escape");
  await dialog.waitFor({ state: "detached" });
  assert.equal(await page.evaluate(() => document.activeElement?.textContent?.trim().startsWith("Filters")), true);
  ok(`${label}: Escape closes the drawer and focus returns to Filters`);

  await filters.click();
  await dialog.getByLabel("Sort results").selectOption("price_asc");
  await dialog.getByRole("checkbox").first().check();
  const amenity = await dialog.getByRole("checkbox").first().evaluate((el) => el.closest("label")?.textContent?.trim());
  await dialog.getByRole("button", { name: /^Show/ }).click();
  await dialog.waitFor({ state: "detached" });
  await page.waitForURL(/sort=price_asc/);
  const search = new URL(page.url()).search;
  assert.match(search, /amenities=/);
  // the address changes a moment before React Router commits the new state and the new request is answered: wait for both
  await page.getByRole("button", { name: "Filters (2)" }).waitFor();
  await page.getByRole("list", { name: "Search results" }).waitFor();
  await page.waitForFunction(() => !document.querySelector('[aria-label="Loading stays"]') && /^[\d,]+ stays?$/.test(document.querySelector("#home-title ~ p[role=status]")?.textContent ?? ""));
  const total = (await page.locator("#home-title ~ p[role=status]").innerText()).trim();
  assert.notEqual(total, status, "the filter must change the number of stays");
  const prices = await page.getByRole("list", { name: "Search results" }).locator("> li").evaluateAll(
    (items) => items.map((li) => Number((li.textContent.match(/\$\s?([\d,]+)/) ?? [])[1]?.replace(",", ""))).filter(Number.isFinite));
  assert.ok(prices.length > 1, "prices read from cards");
  assert.deepEqual(prices, [...prices].sort((a, b) => a - b), `prices must ascend: ${prices}`);
  ok(`${label}: amenity "${amenity}" + price low-to-high applied`, `${search}; ${status} -> ${total}; prices on page 1: ${prices.join(", ")}`);
  ok(`${label}: Filters button shows the count`, "Filters (2): amenity + sort");
  await page.screenshot({ path: `${out}/us43-${label}-filtered.png` });

  // reload keeps the same search
  await page.reload();
  await page.getByRole("list", { name: "Search results" }).waitFor();
  assert.equal(new URL(page.url()).search, search);
  ok(`${label}: reload keeps the filters`);

  // empty state: price range that matches nothing is impossible via the slider, so use a city with no listings
  await page.goto(base + "/?city=Nowhereville");
  await page.getByText("No stays match your search").waitFor();
  ok(`${label}: empty state for a city with no stays`);
  await page.screenshot({ path: `${out}/us43-${label}-empty.png` });

  // bad filter link
  await page.goto(base + "/?min_price=900&max_price=10");
  await page.getByRole("alert").waitFor();
  ok(`${label}: invalid filter link shows an alert`, (await page.getByRole("alert").first().innerText()).split("\n")[0]);

  assert.deepEqual(problems, [], `browser errors: ${problems.join(" | ")}`);
  ok(`${label}: no console or page errors`);
  await ctx.close();
}
await browser.close();
console.log(`\n${results.length} checks passed`);
