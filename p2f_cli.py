#!/usr/bin/env python3
"""P2F 离线查库命令行：供 Claude Code skill（.claude/skills/poe2）或任何脚本直接调用。

    python3 p2f_cli.py --list                      # 列出全部工具及参数
    python3 p2f_cli.py search_uniques '{"query":"献祭之心"}'
    echo '{"skill_name":"火球术"}' | python3 p2f_cli.py get_skill_detail -

直接复用 Agent 里的 dispatch_tool，输出 JSON；无需 API Key、无需启动网页服务。
"""
from __future__ import annotations

import json
import sys

from agent_demo import DATA_PATH, TOOLS, UNIQUES_PATH, ModDatabase, dispatch_tool


def main(argv: list[str]) -> int:
    if len(argv) < 2 or argv[1] in ("-h", "--help"):
        print(__doc__)
        return 0
    if argv[1] == "--list":
        for t in TOOLS:
            fn = t["function"]
            print(f"## {fn['name']}\n{fn.get('description', '')}\n参数: "
                  + json.dumps(fn.get("parameters", {}), ensure_ascii=False) + "\n")
        return 0
    name = argv[1]
    raw = argv[2] if len(argv) > 2 else "{}"
    if raw == "-":
        raw = sys.stdin.read()
    try:
        args = json.loads(raw or "{}")
    except json.JSONDecodeError as e:
        print(json.dumps({"error": f"参数不是合法 JSON: {e}"}, ensure_ascii=False))
        return 2
    if name not in {t["function"]["name"] for t in TOOLS}:
        print(json.dumps({"error": f"未知工具 {name}，用 --list 查看"}, ensure_ascii=False))
        return 2
    db = ModDatabase(DATA_PATH, UNIQUES_PATH)
    try:
        print(dispatch_tool(db, name, args))
    except TypeError as e:  # 参数名不对：提示用 --list 查看
        print(json.dumps({"error": f"参数错误: {e}；用 --list 查看 {name} 的参数"}, ensure_ascii=False))
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
