#!/usr/bin/env python3
"""P2F Trade Agent 本地桥接服务：Claude Code ⇄ Chrome 扩展。

    python3 trade_agent/bridge.py            # 监听 127.0.0.1:8766

- CLI / skill 通过 POST /api/jobs 下发任务并等待结果；
- 扩展（在已登录的 trade 页面里执行）通过 GET /ext/poll 长轮询取任务、POST /ext/result 回传。
安全：只绑定 127.0.0.1；所有接口需要 X-P2F-Token（首次启动生成，存 ~/.p2f_trade_token）；校验 Host 头防 DNS rebinding；
不设置任何 CORS 头，网页脚本无法跨域调用。
"""
from __future__ import annotations

import json
import os
import secrets
import sys
import threading
import time
import uuid
from collections import deque
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

DEFAULT_PORT = 8766
TOKEN_PATH = Path.home() / ".p2f_trade_token"
EXT_ALIVE_SEC = 60


def load_token() -> str:
    env = os.environ.get("P2F_TRADE_TOKEN")
    if env:
        return env
    if TOKEN_PATH.exists():
        return TOKEN_PATH.read_text().strip()
    tok = secrets.token_urlsafe(24)
    TOKEN_PATH.write_text(tok)
    TOKEN_PATH.chmod(0o600)
    return tok


class JobBroker:
    """任务队列 + 结果等待（与 HTTP 解耦，便于测试）。"""

    def __init__(self):
        self.cv = threading.Condition()
        self.pending: deque[dict] = deque()
        self.results: dict[str, dict] = {}
        self.last_poll = 0.0

    def submit(self, job_type: str, params: dict, timeout: float) -> dict:
        jid = uuid.uuid4().hex
        with self.cv:
            self.pending.append({"id": jid, "type": job_type, "params": params})
            self.cv.notify_all()
            deadline = time.time() + timeout
            while jid not in self.results:
                left = deadline - time.time()
                if left <= 0:
                    self.pending = deque(j for j in self.pending if j["id"] != jid)
                    return {"error": f"等待扩展结果超时（{timeout:.0f}s）：确认 Chrome 已装扩展并打开了 trade2 页面"}
                self.cv.wait(left)
            return self.results.pop(jid)

    def poll(self, wait: float) -> dict | None:
        with self.cv:
            self.last_poll = time.time()
            if not self.pending:
                self.cv.wait(wait)
            self.last_poll = time.time()
            return self.pending.popleft() if self.pending else None

    def finish(self, jid: str, payload: dict) -> None:
        with self.cv:
            self.results[jid] = payload
            self.cv.notify_all()

    def extension_connected(self) -> bool:
        return time.time() - self.last_poll < EXT_ALIVE_SEC


def make_handler(broker: JobBroker, token: str, port_getter):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def _send(self, code: int, obj=None):
            body = b"" if obj is None else json.dumps(obj, ensure_ascii=False).encode("utf-8")
            self.send_response(code)
            if body:
                self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def _authorized(self) -> bool:
            host = (self.headers.get("Host") or "").split(":")[0]
            if host not in ("127.0.0.1", "localhost"):
                self._send(403, {"error": "bad host"})
                return False
            if not secrets.compare_digest(self.headers.get("X-P2F-Token", ""), token):
                print(f"[拒绝] {self.command} {self.path} 令牌不匹配（扩展设置页里的令牌是否粘贴正确？）", file=sys.stderr, flush=True)
                self._send(401, {"error": "bad token"})
                return False
            return True

        def _body(self) -> dict:
            n = int(self.headers.get("Content-Length") or 0)
            return json.loads(self.rfile.read(n) or b"{}") if n else {}

        def do_GET(self):
            if not self._authorized():
                return
            u = urlparse(self.path)
            if u.path == "/api/status":
                self._send(200, {"extension_connected": broker.extension_connected()})
            elif u.path == "/ext/poll":
                wait = min(float(parse_qs(u.query).get("wait", ["25"])[0]), 30)
                job = broker.poll(wait)
                self._send(200, job) if job else self._send(204)
            else:
                self._send(404, {"error": "not found"})

        def do_POST(self):
            if not self._authorized():
                return
            try:
                body = self._body()
            except (ValueError, json.JSONDecodeError):
                return self._send(400, {"error": "bad json"})
            if self.path == "/api/jobs":
                jt = body.get("type")
                if not isinstance(jt, str) or not jt:
                    return self._send(400, {"error": "missing type"})
                timeout = min(float(body.get("timeout") or 90), 300)
                self._send(200, broker.submit(jt, body.get("params") or {}, timeout))
            elif self.path == "/ext/result":
                if not body.get("id"):
                    return self._send(400, {"error": "missing id"})
                broker.finish(body["id"], {k: body[k] for k in ("ok", "data", "error") if k in body})
                self._send(200, {"ok": True})
            else:
                self._send(404, {"error": "not found"})

    return Handler


def serve(port: int = DEFAULT_PORT, token: str | None = None):
    token = token or load_token()
    broker = JobBroker()
    srv = ThreadingHTTPServer(("127.0.0.1", port), make_handler(broker, token, lambda: port))
    srv.daemon_threads = True
    return srv, broker, token


def main() -> int:
    port = int(os.environ.get("P2F_TRADE_PORT") or DEFAULT_PORT)
    srv, _, _ = serve(port)
    print(f"P2F Trade Agent 桥接已启动：http://127.0.0.1:{port}  （令牌见 {TOKEN_PATH}，粘贴到扩展设置页）", flush=True)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    return 0


if __name__ == "__main__":
    sys.exit(main())
