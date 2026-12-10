#!/usr/bin/env python3
"""向 Chrome 扩展下发 trade 查询（经本地桥接）。供 Claude Code skill 或手动使用。

    python3 trade_agent/trade_cli.py status
    python3 trade_agent/trade_cli.py data stats                      # 词缀 id 表（/api/trade2/data/stats）
    python3 trade_agent/trade_cli.py data leagues
    python3 trade_agent/trade_cli.py search --league "<联盟名>" --limit 10 '<trade query JSON>'
    echo '<query JSON>' | python3 trade_agent/trade_cli.py search --league X -

query JSON 即 trade 网站「搜索」请求体里的 query 部分，例如：
    {"query":{"status":{"option":"online"},"type":"Sapphire Ring",
              "filters":{"trade_filters":{"filters":{"price":{"max":10,"option":"divine"}}}}},
     "sort":{"price":"asc"}}
只读：扩展只允许 search / fetch / data 三类接口，不会密语、购买或发任何消息。
"""
from __future__ import annotations

import json
import sys
import urllib.error
import urllib.request

sys.path.insert(0, __import__("os").path.dirname(__file__))
from bridge import DEFAULT_PORT, load_token  # noqa: E402


def call(method: str, path: str, body: dict | None = None, port: int = DEFAULT_PORT, timeout: float = 120):
    req = urllib.request.Request(
        f"http://127.0.0.1:{port}{path}",
        data=None if body is None else json.dumps(body).encode(),
        headers={"X-P2F-Token": load_token(), "Content-Type": "application/json"},
        method=method,
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read() or b"{}")
    except urllib.error.URLError as e:
        return {"error": f"连不上桥接服务（先运行 python3 trade_agent/bridge.py）: {e.reason}"}


def run_job(job_type: str, params: dict, timeout: float = 90) -> dict:
    return call("POST", "/api/jobs", {"type": job_type, "params": params, "timeout": timeout}, timeout=timeout + 15)


def main(argv: list[str]) -> int:
    a = argv[1:]
    if not a or a[0] in ("-h", "--help"):
        print(__doc__)
        return 0
    if a[0] == "status":
        res = call("GET", "/api/status")
    elif a[0] == "data" and len(a) == 2:
        res = run_job("data", {"name": a[1]})
    elif a[0] == "search":
        league, limit, realm, rest = None, 10, "poe2", []
        it = iter(a[1:])
        for x in it:
            if x == "--league":
                league = next(it, None)
            elif x == "--limit":
                limit = int(next(it, 10))
            elif x == "--realm":
                realm = next(it, "poe2")
            else:
                rest.append(x)
        if not league or not rest:
            print(json.dumps({"error": "用法: search --league <联盟> [--limit N] '<query JSON>'"}, ensure_ascii=False))
            return 2
        raw = sys.stdin.read() if rest[0] == "-" else rest[0]
        try:
            query = json.loads(raw)
        except json.JSONDecodeError as e:
            print(json.dumps({"error": f"query 不是合法 JSON: {e}"}, ensure_ascii=False))
            return 2
        res = run_job("search", {"league": league, "realm": realm, "limit": limit, "body": query})
    else:
        print(__doc__)
        return 2
    print(json.dumps(res, ensure_ascii=False))
    return 2 if "error" in res else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
