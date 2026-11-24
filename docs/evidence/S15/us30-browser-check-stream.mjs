import { chromium } from "playwright-core";
import { execSync } from "node:child_process";
const S = process.argv[2];
const browser = await chromium.launch({ executablePath: "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome", headless: true });
const page = await (await browser.newContext()).newPage();
await page.goto("http://localhost:5173/");
const mk = (sub, role) => execSync(`cd "/Users/ritchit/Desktop/Agentic AI Project /airbnb-prototype" && .venv/bin/python -W ignore -c "import jwt,time,sys;print(jwt.encode({'sub':sys.argv[1],'role':sys.argv[2],'exp':int(time.time())+900},'change-me-dev-only',algorithm='HS256'))" ${sub} ${role} 2>/dev/null`).toString().trim();
const guest = mk("guest-demo", "guest"), other = mk("guest-other", "guest"), host = mk("host-demo", "host");
// 1. submit through the Vite proxy with the real client code
const task = await page.evaluate(async (token) => {
  const api = await import("/src/lib/api.ts"); const ai = await import("/src/lib/ai.ts");
  api.configureApi({ getToken: () => token, onUnauthorized: () => {} });
  return await ai.submitRequest("  Two nights in San Jose for two, under $250, parking and a kitchen, rating 4.5+  ");
}, guest);
console.log("1. submitRequest through the Vite proxy ->", JSON.stringify(task));
const trace = await page.evaluate(async ({ token, id }) => { const r = await fetch(`/ai/tasks/${id}`, { headers: { Authorization: `Bearer ${token}` } }); return (await r.json()).data.trace_id; }, { token: guest, id: task.task_id });
// 2. open the stream, then let stand-in agents debate
const watch = page.evaluate(({ token, id }) => new Promise(async (resolve) => {
  const { buildDebate } = await import("/src/lib/debate.ts");
  const ws = new WebSocket(`ws://${location.host}/ai/tasks/${id}/stream?token=${token}`);
  const messages = [], changes = [], seen = [];
  ws.onmessage = (e) => { const m = JSON.parse(e.data); seen.push(m.type + (m.replay ? "(replay)" : "")); if (m.type === "state_change") changes.push(m); else if (m.type !== "ping") messages.push(m); };
  setTimeout(() => { ws.close(); resolve({ seen, debate: buildDebate(messages, changes), count: messages.length }); }, 16000);
}), { token: guest, id: task.task_id });
await new Promise((r) => setTimeout(r, 3000));
execSync(`cd "/Users/ritchit/Desktop/Agentic AI Project /airbnb-prototype" && PYTHONPATH=shared/event-contracts/src:shared/platform/src .venv/bin/python ${S}/debate3.py ${task.task_id} ${trace} split`, { stdio: "inherit" });
const out = await watch;
const d = out.debate;
console.log("2. frames seen by a real browser WebSocket through the proxy:", out.seen.filter((x) => x !== "ping").length, "| first:", out.seen.slice(0, 3).join(", "));
console.log("   buildDebate on them -> task state:", d.taskState, "| history:", d.history.map((h) => h.state).join(" > "));
console.log("   agents:", JSON.stringify(d.agents));
console.log("   opinions:", d.opinions.map((o) => `${o.agent}->${o.top1}@${o.confidence}`).join(", "));
console.log("   challenges:", d.challenges.map((c) => `${c.kind}:${c.to}`).join(", "), "| votes:", d.votes.map((v) => `${v.agent}:${v.vote}`).join(", "));
console.log("   final outcome:", d.final?.outcome, "| dissent:", JSON.stringify(d.final?.dissent), "| explained:", !!d.explained, "| requirements:", JSON.stringify(d.requirements));
// 3. a fresh connection replays everything (a browser refresh)
const replay = await page.evaluate(({ token, id }) => new Promise(async (resolve) => {
  const { buildDebate } = await import("/src/lib/debate.ts");
  const ws = new WebSocket(`ws://${location.host}/ai/tasks/${id}/stream?token=${token}`);
  const messages = [], changes = [], flags = new Set();
  ws.onmessage = (e) => { const m = JSON.parse(e.data); flags.add(String(m.replay)); if (m.type === "state_change") changes.push(m); else if (m.type !== "ping") messages.push(m); };
  setTimeout(() => { ws.close(); resolve({ flags: [...flags], debate: buildDebate(messages, changes) }); }, 2500);
}), { token: guest, id: task.task_id });
console.log("3. a refresh (new connection): replay flags", JSON.stringify(replay.flags), "| same opinions/votes/final:", replay.debate.opinions.length === d.opinions.length && replay.debate.votes.length === d.votes.length && replay.debate.final?.outcome === d.final?.outcome, "| state:", replay.debate.taskState);
// 4. close codes through the proxy
for (const [label, tok, id] of [["bad token", "junk", task.task_id], ["host token", host, task.task_id], ["someone else's task", other, task.task_id], ["unknown task", guest, "task-nope"]]) {
  const code = await page.evaluate(({ tok, id }) => new Promise((resolve) => { const ws = new WebSocket(`ws://${location.host}/ai/tasks/${id}/stream?token=${tok}`); ws.onclose = (e) => resolve(e.code); setTimeout(() => resolve("none"), 4000); }), { tok, id });
  console.log(`4. ${label}: close code ${code}`);
}
await browser.close();
