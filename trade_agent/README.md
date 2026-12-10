# P2F Trade Agent

让本机的 Claude Code / P2F 通过**你已登录的 Chrome** 做 PoE2 trade 只读查价。思路与公司内部「浏览器扩展 + 本地 agent」一致：扩展在页面里借用登录态执行，本地桥接负责和 Claude 对话。

```
Claude Code ──trade_cli.py──▶ bridge.py (127.0.0.1:8766) ◀──长轮询── 扩展 background.js ──▶ trade2 页面 content.js ──▶ 官方 trade 接口
```

## 安装
1. `python3 trade_agent/bridge.py`（首次会生成令牌 `~/.p2f_trade_token`）。
2. Chrome → `chrome://extensions` → 打开「开发者模式」→「加载已解压的扩展程序」→ 选 `trade_agent/extension/`。
3. 扩展「详情 → 扩展程序选项」粘贴令牌并保存。
4. 在这个 Chrome 里打开并登录 `https://www.pathofexile.com/trade2`（国服 `poe.game.qq.com/trade2` 也已在 manifest 里放行，但接口路径未验证）。
5. `python3 trade_agent/trade_cli.py status` 应显示 `extension_connected: true`。

## 安全设计
- 桥接只绑定 127.0.0.1，所有接口要令牌，校验 Host 头，不设置 CORS 头；令牌文件权限 0600。
- 扩展只放行 `search` / `fetch` / `data` 三类 trade 接口；返回里去掉了密语令牌，不做密语、购买、发消息。
- 请求串行 + 最小间隔 1.5s，读取 `X-Rate-Limit-*` 逼近上限时主动等待，429 按 `Retry-After` 退避。请保持低频使用。

## 状态
桥接与 CLI 有单元测试（`tests/test_trade_bridge.py`）。扩展已在国际服 `pathofexile.com/trade2` 的 `Standard` 联盟实测通过：`data leagues`、`search`（含取挂牌）均返回正常。
注意：挂牌里的词缀是结构化对象（`description` / `hash` / `mods.magnitudes`），不是纯文本；部分挂牌的 `explicitMods` 为空（如未鉴定物品），解析时要容错。国服 `poe.game.qq.com` 未验证。
