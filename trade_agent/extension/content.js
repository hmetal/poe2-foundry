// 运行在 trade2 页面内：同源 fetch，自动带上你的登录 Cookie。只读：仅放行 search / fetch / data 三类接口。
(() => {
  const ORIGIN = location.origin;
  const MIN_GAP_MS = 1500;
  let chain = Promise.resolve();
  let lastAt = 0;
  const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

  // 串行 + 限速：读 X-Rate-Limit-*-State，逼近上限就等到窗口结束；429 按 Retry-After 退避。
  function gated(fn) {
    const p = chain.then(async () => {
      const wait = lastAt + MIN_GAP_MS - Date.now();
      if (wait > 0) await sleep(wait);
      try { return await fn(); } finally { lastAt = Date.now(); }
    });
    chain = p.catch(() => {});
    return p;
  }

  async function backoffFromHeaders(res) {
    for (const kind of ["ip", "account"]) {
      const rules = (res.headers.get(`x-rate-limit-${kind}`) || "").split(",").filter(Boolean);
      const states = (res.headers.get(`x-rate-limit-${kind}-state`) || "").split(",").filter(Boolean);
      for (let i = 0; i < rules.length && i < states.length; i++) {
        const [max, period] = rules[i].split(":").map(Number);
        const [used] = states[i].split(":").map(Number);
        if (used >= max - 1) await sleep(period * 1000);
      }
    }
  }

  async function api(method, path, body) {
    for (let attempt = 0; attempt < 2; attempt++) {
      const res = await gated(() => fetch(ORIGIN + path, {
        method,
        credentials: "include",
        headers: body ? { "Content-Type": "application/json" } : {},
        body: body ? JSON.stringify(body) : undefined,
      }));
      if (res.status === 429 && attempt === 0) {
        await sleep((Number(res.headers.get("retry-after")) || 10) * 1000 + 1000);
        continue;
      }
      await backoffFromHeaders(res);
      if (!res.ok) throw new Error(`HTTP ${res.status} ${path}: ${(await res.text()).slice(0, 300)}`);
      return res.json();
    }
    throw new Error("被限流（429），稍后再试");
  }

  // 去掉 whisper 令牌等「联系卖家」相关字段，只留价格与物品信息
  function slim(entry) {
    const it = entry.item || {};
    const l = entry.listing || {};
    return {
      id: entry.id,
      price: l.price || null,
      indexed: l.indexed,
      seller_online: !!(l.account && l.account.online),
      item: {
        name: it.name, typeLine: it.typeLine, baseType: it.baseType, rarity: it.rarity, ilvl: it.ilvl,
        implicitMods: it.implicitMods, explicitMods: it.explicitMods, runeMods: it.runeMods,
        enchantMods: it.enchantMods, fracturedMods: it.fracturedMods, desecratedMods: it.desecratedMods,
        properties: it.properties, requirements: it.requirements, corrupted: it.corrupted,
      },
    };
  }

  const handlers = {
    async data({ name }) {
      if (!/^[a-z]+$/.test(name || "")) throw new Error("data 名称不合法");
      return api("GET", `/api/trade2/data/${name}`);
    },
    async search({ league, realm = "poe2", limit = 10, body }) {
      if (!league || !body) throw new Error("search 需要 league 与 body");
      if (!/^[\w.\-]+$/.test(realm)) throw new Error("realm 不合法");
      const s = await api("POST", `/api/trade2/search/${realm}/${encodeURIComponent(league)}`, body);
      const ids = (s.result || []).slice(0, Math.min(limit, 40));
      const items = [];
      for (let i = 0; i < ids.length; i += 10) {
        const batch = ids.slice(i, i + 10).join(",");
        const f = await api("GET", `/api/trade2/fetch/${batch}?query=${s.id}&realm=${realm}`);
        items.push(...(f.result || []).filter(Boolean).map(slim));
      }
      return {
        total: s.total, search_id: s.id, returned: items.length,
        url: `${ORIGIN}/trade2/search/${realm}/${encodeURIComponent(league)}/${s.id}`,
        items,
      };
    },
  };

  chrome.runtime.onMessage.addListener((msg, _sender, sendResponse) => {
    if (msg?.type !== "p2f-job") return;
    const h = handlers[msg.job.type];
    if (!h) { sendResponse({ ok: false, error: "不支持的任务类型: " + msg.job.type }); return; }
    h(msg.job.params || {}).then(
      (data) => sendResponse({ ok: true, data }),
      (e) => sendResponse({ ok: false, error: String(e.message || e) }),
    );
    return true; // 异步响应
  });
})();
