# 在 Claude / Claude Code 中使用 P2F

P2F 提供两种免 API Key 的 Claude 用法，也兼容直接填 Anthropic API Key。

| 方式 | 适合 | 需要网页服务 | 需要 API Key |
| --- | --- | --- | --- |
| A. Claude Code skill（推荐） | 在终端 / IDE 的 Claude Code 会话里直接问 PoE2 问题 | 否 | 否 |
| B. 网页端使用 `claude-cli` 后端 | 想用 P2F 网页工作台（图鉴联动、天赋规划器、多专家模式）并用你的 Claude 登录态 | 是 | 否 |
| C. Anthropic OpenAI 兼容端点 | 已有 API Key | 是 | 是 |

## A. Claude Code skill

仓库自带 `.claude/skills/poe2`。

```bash
git clone <本仓库> && cd poe2-foundry
claude            # 在仓库目录启动 Claude Code
```

直接提问即可，例如：

- 「盾墙吃近战攻击伤害提高吗？」
- 「哪些暗金能加法术暴击？」
- 「魔巫到火之化身要点多少天赋？」

Claude 会通过 `p2f_cli.py` 查询本地离线库（词缀 / 暗金 / 技能 / 天赋树等）并基于结果作答，不使用 PoE1 或模型记忆里的数值；查不到会如实说明。

### 命令行入口 `p2f_cli.py`

skill 调用的就是它，你也可以手动用：

```bash
python3 p2f_cli.py --list                                  # 16 个工具及参数 schema
python3 p2f_cli.py search_uniques '{"keywords":["献祭之心"]}'
python3 p2f_cli.py search_skills '{"keywords":["盾墙"]}'
python3 p2f_cli.py get_skill_detail '{"slug":"Shield_Wall"}'
python3 p2f_cli.py shortest_passive_path '{"start":"魔巫","targets":["火之化身"]}'
echo '{"keywords":["暴击"]}' | python3 p2f_cli.py search_mods -   # 参数从 stdin 读
```

输出为 JSON；参数名错误或工具名不存在时返回 `{"error": ...}` 且退出码为 2。

### 限制

- skill 只在本仓库目录内的会话生效（数据在 `output/`）。
- 只提供查库工具；多专家并发、天赋规划器等是网页端功能。

## B. 网页端使用 `claude-cli` 后端

调用本机已登录的 `claude -p`，不需要 API Key。

1. 先确认 `claude` 命令可用且已登录。
2. `python3 web_ui.py`，打开设置中心 →「＋ 自定义服务商」。
3. Base URL 填 `claude-cli`，Model 填 `sonnet` / `opus` / `haiku`（或完整模型名），API Key 留空。

实现见 [claude_cli.py](claude_cli.py)：把对话和工具列表渲染成文本，要求 Claude 只输出 `{"tool_calls":[...]}` 或 `{"content":"..."}`，再还原成 OpenAI 格式，Agent 循环无需改动。调用时禁用 Claude 的全部内置工具，且不加载你的用户 / 项目配置。

注意：

- 每轮都会起一个 `claude` 进程，比直连 API 慢几秒；多专家模式并发多个进程，更慢，也更耗订阅额度。建议先用经典单 Agent 模式。
- 工具调用靠提示词约束而非原生 function calling，输出格式不对时会重试一次，仍失败则把原文当作最终回答。

## C. Anthropic OpenAI 兼容端点

「＋ 自定义服务商」：Base URL `https://api.anthropic.com/v1`，Model 如 `claude-sonnet-5-5`，填入你的 API Key。

## D. 联动 Path of Building PoE2（实验性）

P2F 自己没有伤害计算引擎；如果本机同级目录有 [PathOfBuilding-PoE2](https://github.com/PathOfBuildingCommunity/PathOfBuilding-PoE2)，可以用它的无界面模式当计算器：

```bash
python3 pob/pob_bridge.py --doctor        # 检查环境
python3 pob/pob_bridge.py '<POB2 分享码>'  # 或 XML 文件路径；--all 输出全部数值
```

依赖：`brew install luajit luarocks`，再 `luarocks --lua-dir=$(brew --prefix luajit) --lua-version=5.1 --tree ~/.luarocks-p2f install luautf8`；PoB2 目录可用 `POB2_DIR` 指定。输出 Life / ES / TotalDPS / 抗性 / EHP 等，Claude Code skill 会在用户给出构筑码时自动使用。

限制：只做「构筑 → 数值」；还不能把 P2F 的图鉴数据（词缀、暗金）写入 PoB2 做 what-if。

## 常见问题

- **skill 没出现**：skill 在会话启动时加载，新增后需重启 `claude`，并确认在仓库根目录。
- **`未找到 claude 命令`**：安装 Claude Code 并登录后再试 B 方式。
- **想让 skill 在任意目录可用**：需要做成 Claude Code plugin 并随附数据，目前未提供。
