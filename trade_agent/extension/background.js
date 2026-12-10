// 长轮询本机桥接取任务 → 转给已打开的 trade2 页面（content.js）执行 → 回传结果。
const TRADE_URLS = ["https://www.pathofexile.com/trade2/*", "https://poe.game.qq.com/trade2/*"];
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
let running = false;

async function cfg() {
  return chrome.storage.local.get({ token: "", bridge: "http://127.0.0.1:8766" });
}

async function post(bridge, token, path, body) {
  await fetch(bridge + path, {
    method: "POST",
    headers: { "X-P2F-Token": token, "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
}

async function runJob(job) {
  const tabs = await chrome.tabs.query({ url: TRADE_URLS });
  if (!tabs.length) {
    return { ok: false, error: "没有打开的 trade2 页面：请在 Chrome 里打开 pathofexile.com/trade2 并登录" };
  }
  try {
    return await chrome.tabs.sendMessage(tabs[0].id, { type: "p2f-job", job });
  } catch (e) {
    return { ok: false, error: "页面未响应（刷新一下 trade2 页面再试）: " + e.message };
  }
}

async function loop() {
  if (running) return;
  running = true;
  for (;;) {
    try {
      const { token, bridge } = await cfg();
      if (!token) { await sleep(5000); continue; }
      const r = await fetch(`${bridge}/ext/poll?wait=25`, { headers: { "X-P2F-Token": token } });
      if (r.status === 200) {
        const job = await r.json();
        const res = await runJob(job);
        await post(bridge, token, "/ext/result", { id: job.id, ...res });
      } else if (r.status !== 204) {
        await sleep(3000);
      }
    } catch (e) {
      await sleep(3000);
    }
  }
}

chrome.runtime.onStartup.addListener(loop);
chrome.runtime.onInstalled.addListener(loop);
chrome.alarms.create("keepalive", { periodInMinutes: 0.5 });
chrome.alarms.onAlarm.addListener(loop);
loop();
