"""Trade Agent 桥接服务测试：真实起一个本地 HTTP 服务，用线程模拟 Chrome 扩展取任务/回传结果。"""
from __future__ import annotations

import json
import sys
import threading
import unittest
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "trade_agent"))
import bridge  # noqa: E402

TOKEN = "test-token"


def http(port, method, path, body=None, token=TOKEN, host=None):
    req = urllib.request.Request(
        f"http://127.0.0.1:{port}{path}",
        data=None if body is None else json.dumps(body).encode(),
        headers={"X-P2F-Token": token, **({"Host": host} if host else {})},
        method=method,
    )
    try:
        with urllib.request.urlopen(req, timeout=10) as r:
            raw = r.read()
            return r.status, (json.loads(raw) if raw else None)
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read() or b"null")


class BridgeTests(unittest.TestCase):
    def setUp(self):
        self.srv, self.broker, _ = bridge.serve(0, TOKEN)
        self.port = self.srv.server_address[1]
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()
        self.addCleanup(self.srv.server_close)
        self.addCleanup(self.srv.shutdown)

    def fake_extension(self, handler):
        def loop():
            st, job = http(self.port, "GET", "/ext/poll?wait=5")
            if st == 200:
                http(self.port, "POST", "/ext/result", {"id": job["id"], **handler(job)})
        t = threading.Thread(target=loop, daemon=True)
        t.start()
        return t

    def test_job_roundtrip(self):
        t = self.fake_extension(lambda job: {"ok": True, "data": {"echo": job["params"], "type": job["type"]}})
        st, res = http(self.port, "POST", "/api/jobs", {"type": "search", "params": {"league": "X"}, "timeout": 10})
        t.join(5)
        self.assertEqual(st, 200)
        self.assertEqual(res["data"], {"echo": {"league": "X"}, "type": "search"})

    def test_extension_error_is_passed_through(self):
        t = self.fake_extension(lambda job: {"ok": False, "error": "没有打开的 trade2 页面"})
        _, res = http(self.port, "POST", "/api/jobs", {"type": "data", "params": {}, "timeout": 10})
        t.join(5)
        self.assertEqual(res["error"], "没有打开的 trade2 页面")

    def test_timeout_without_extension(self):
        _, res = http(self.port, "POST", "/api/jobs", {"type": "data", "timeout": 0.3})
        self.assertIn("超时", res["error"])
        self.assertEqual(len(self.broker.pending), 0)  # 超时任务不应留在队列里被扩展晚取走

    def test_status_reflects_polling(self):
        self.assertFalse(http(self.port, "GET", "/api/status")[1]["extension_connected"])
        http(self.port, "GET", "/ext/poll?wait=0.1")
        self.assertTrue(http(self.port, "GET", "/api/status")[1]["extension_connected"])

    def test_poll_returns_204_when_idle(self):
        self.assertEqual(http(self.port, "GET", "/ext/poll?wait=0.1")[0], 204)

    def test_auth_and_host_checks(self):
        self.assertEqual(http(self.port, "GET", "/api/status", token="wrong")[0], 401)
        self.assertEqual(http(self.port, "GET", "/api/status", host="evil.example.com")[0], 403)

    def test_bad_requests(self):
        self.assertEqual(http(self.port, "POST", "/api/jobs", {"params": {}})[0], 400)
        self.assertEqual(http(self.port, "POST", "/ext/result", {"ok": True})[0], 400)
        self.assertEqual(http(self.port, "GET", "/nope")[0], 404)


if __name__ == "__main__":
    unittest.main()
