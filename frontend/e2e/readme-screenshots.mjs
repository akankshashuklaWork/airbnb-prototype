// Screenshots of the home page for README.md, with sample listings so the picture is readable.
//   from frontend/:  BASE_URL=http://127.0.0.1:5173 node e2e/readme-screenshots.mjs <folder>   (writes home-desktop.png, home-phone.png)
// Needs only the Vite dev server. The search and city-suggestion answers are stand-ins made in the browser: the layout,
// the destination photos and the stay pictures are the real app; the stays and prices are sample data, not the dev database.
import assert from "node:assert/strict";
import { chromium } from "playwright-core";

const base = process.env.BASE_URL ?? "http://127.0.0.1:5173";
const out = process.argv[2];
assert.ok(out, "give a folder for the screenshots");

const STAYS = [
  ["Sunny loft near Santana Row", "LOFT", "San Jose", 189, 4.9, 212, ["wifi", "kitchen", "parking", "workspace"]],
  ["Quiet cabin with a hot tub", "CABIN", "Lake Tahoe", 245, 4.8, 96, ["wifi", "kitchen", "fireplace", "hot_tub"]],
  ["Garden apartment by the park", "APARTMENT", "Seattle", 132, 4.7, 158, ["wifi", "kitchen", "washer"]],
  ["Modern house with a patio", "HOUSE", "Austin", 210, 4.8, 77, ["wifi", "parking", "bbq", "pool"]],
  ["Downtown condo, walk to transit", "CONDO", "San Francisco", 228, 4.6, 301, ["wifi", "kitchen", "gym"]],
  ["Bright loft with a workspace", "LOFT", "Denver", 149, 4.9, 64, ["wifi", "workspace", "heating"]],
  ["Family house near the river", "HOUSE", "Portland", 176, 4.7, 119, ["wifi", "kitchen", "parking", "washer"]],
  ["Studio apartment, quiet street", "APARTMENT", "San Jose", 98, 4.5, 143, ["wifi", "kitchen"]],
].map(([title, type, city, price, rating, reviews, amenities], i) => ({
  property_id: `property-sample-${i + 1}`, title, property_type: type, city, state: city === "Seattle" ? "WA" : city === "Austin" ? "TX" : city === "Denver" ? "CO" : city === "Portland" ? "OR" : "CA",
  nightly_price: price, cleaning_fee: 40, capacity: 4, bedrooms: 2, bathrooms: 1.5, rating, review_count: reviews, amenities, images: [],
}));
const CITIES = [["San Jose", "CA"], ["San Francisco", "CA"], ["Seattle", "WA"], ["Austin", "TX"], ["Denver", "CO"], ["Portland", "OR"]]
  .map(([city, state]) => ({ city, state, count: 40 }));

const browser = await chromium.launch({ executablePath: "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome", headless: true });
for (const [label, width, height] of [["desktop", 1280, 860], ["phone", 390, 844]]) {
  const context = await browser.newContext({ viewport: { width, height }, deviceScaleFactor: label === "phone" ? 2 : 1 });
  const page = await context.newPage();
  const problems = [];
  page.on("pageerror", (e) => problems.push(`pageerror: ${e.message}`));
  await page.routeWebSocket(/\/ws\?/, () => {});
  await page.route(/\/properties\/search$/, (route) => route.fulfill({ contentType: "application/json", body: JSON.stringify({
    data: STAYS, page: { page: 1, page_size: 20, total: STAYS.length }, trace_id: "trace-readme-sample", meta: { cache: "MISS", took_ms: 12, strategy: "cached" } }) }));
  await page.route(/\/properties\/facets$/, (route) => route.fulfill({ contentType: "application/json", body: JSON.stringify({ data: {
    cities: CITIES, property_types: [["LOFT", 2], ["APARTMENT", 2], ["HOUSE", 2], ["CONDO", 1], ["CABIN", 1]].map(([type, count]) => ({ type, count })),
    amenities: ["wifi", "kitchen", "parking", "pool", "air_conditioning", "heating", "washer", "dryer", "workspace", "gym", "ev_charger", "tv", "hot_tub", "bbq", "balcony", "fireplace"],
    price: { min: 90, max: 250 }, capacity: { max: 8 } } }) }));
  await page.goto(base + "/");
  await page.getByRole("list", { name: "Search results" }).waitFor();
  await page.waitForLoadState("networkidle");
  await page.screenshot({ path: `${out}/home-${label}.png` });
  console.log(`ok: ${label} ${width}x${height}${problems.length ? " problems: " + problems.join(" | ") : ""}`);
  await context.close();
}
await browser.close();
