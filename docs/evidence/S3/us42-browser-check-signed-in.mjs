import { chromium } from "playwright-core";
const browser = await chromium.launch({ executablePath: "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome", headless: true });
for (const role of ["guest", "host"]) for (const w of [1024, 1100, 1280]) {
  const ctx = await browser.newContext({ viewport: { width: w, height: 800 } });
  await ctx.addInitScript((r) => sessionStorage.setItem("airbnb-prototype.session", JSON.stringify({ token: "tok", expiresAt: Date.now() + 600000, user: { id: `${r}-1`, role: r } })), role);
  const p = await ctx.newPage();
  await p.goto("http://localhost:5173/");
  const over = await p.evaluate(() => document.documentElement.scrollWidth > window.innerWidth);
  const gap = await p.evaluate(() => { const s = document.querySelector('[role=search]').getBoundingClientRect(), n = document.querySelector('header nav').getBoundingClientRect(), b = document.querySelector('header a[href="/"]').getBoundingClientRect(); return { searchToNav: Math.round(n.left - s.right), brandToSearch: Math.round(s.left - b.right) }; });
  console.log(`${role} signed in at ${w}px: sideways overflow=${over} | gaps`, JSON.stringify(gap));
  await ctx.close();
}
await browser.close();
