"""POB 联动：分享码解码与环境检查（不真正启动 luajit）。"""
from __future__ import annotations

import base64
import sys
import unittest
import zlib
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "pob"))
import pob_bridge  # noqa: E402

XML = "<PathOfBuilding2><Build level=\"1\"/></PathOfBuilding2>"


class DecodeTests(unittest.TestCase):
    def test_xml_passthrough(self):
        self.assertEqual(pob_bridge.decode_build("  " + XML + "\n"), XML)

    def test_share_code_roundtrip(self):
        code = base64.b64encode(zlib.compress(XML.encode())).decode().replace("+", "-").replace("/", "_")
        self.assertEqual(pob_bridge.decode_build(code.rstrip("=")), XML)

    def test_bad_code_reports_error(self):
        self.assertIn("error", pob_bridge.calc("not-a-code"))


class DoctorTests(unittest.TestCase):
    def test_missing_pob_dir_is_reported_not_raised(self):
        with mock.patch.dict("os.environ", {"POB2_DIR": "/nonexistent/pob2"}):
            res = pob_bridge.calc(XML)
        self.assertIn("未找到 PoB2", res["error"])


if __name__ == "__main__":
    unittest.main()
