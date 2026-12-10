---
name: poe2
description: 回答《流放之路2》(PoE2) 问题：暗金/传奇装备、装备词缀与概率、底材、技能与辅助宝石(1-40级数值)、天赋树与升华、涂油、做装、机制词典、构筑建议。只基于本仓库离线数据库(poe2db.tw/cn)查询作答。用户提到 PoE2、流放之路2、暗金、词缀、天赋、技能宝石、BD 构筑时使用。
---

# PoE2 Foundry 离线查库

本仓库内置 PoE2 全量离线数据（18,000+ 词缀、447 暗金、958 技能/辅助宝石、天赋树）。**不要凭记忆回答 PoE2 具体数值，也不要引用《流放之路1》的内容**——两者是独立的游戏。

## 用法

在仓库根目录运行（无需 API Key、无需启动网页）：

```bash
python3 p2f_cli.py --list                                   # 查看全部工具与参数 schema
python3 p2f_cli.py <工具名> '<JSON 参数>'                   # 返回 JSON
python3 p2f_cli.py search_uniques '{"keywords":["献祭之心"]}'
python3 p2f_cli.py search_skills '{"keywords":["火球"]}'
python3 p2f_cli.py get_skill_detail '{"slug":"Spark"}'      # slug 先用 search_skills 取得
python3 p2f_cli.py shortest_passive_path '{"start":"魔巫","targets":["火之化身"]}'
```

## 工具选择

| 问题类型 | 工具 |
| --- | --- |
| 「堆叠 X 换输出」「A 转化为 B」等机制联查 | `search_mechanism`（首选，一次拿全；`scope` 为 `skills` / `equipment`） |
| 暗金效果、哪些暗金提供某属性 | `search_uniques` |
| 技能 / 辅助宝石，1-40 级数值 | `search_skills` → `get_skill_detail`；全等级排行用 `rank_skills_by_level` |
| 常规词缀、前后缀、权重 | `search_mods`；出词缀概率用 `calc_mod_probability` |
| 底材面板与固有词缀 | `search_bases`；瓦尔腐化附魔 `search_vaal_enchants`；做装 `search_crafting` |
| 天赋、升华、涂油 | `search_passives` / `get_ascendancy` / `search_anoints`；算点用 `shortest_passive_path` |
| 机制术语定义 | `search_keywords` |

## 回答规则

1. 严格紧扣提问范围：只问技能就只查技能，不要扯装备，反之亦然。
2. 数据库查不到就如实说「本地 PoE2 数据库中未找到相关记录」，不要用外部记忆补全。
3. 排序、算点、概率交给工具，不要自己心算。
4. 回复里直接写准确的中文装备名/技能名，结论精炼，不要抄整张装备卡片。
5. 多个独立查询可并行发出。
