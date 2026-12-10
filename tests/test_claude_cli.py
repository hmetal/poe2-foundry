"""Claude CLI 后端与 p2f_cli 测试（不真正调用 claude 进程）。"""
from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import claude_cli  # noqa: E402
import p2f_cli  # noqa: E402

TOOLS = [{"type": "function", "function": {"name": "search_uniques", "description": "d", "parameters": {"type": "object"}}}]


class ExtractJsonTests(unittest.TestCase):
    def test_plain_fenced_and_noisy(self):
        self.assertEqual(claude_cli._extract_json('{"content":"a"}'), {"content": "a"})
        self.assertEqual(claude_cli._extract_json('```json\n{"content":"a"}\n```'), {"content": "a"})
        self.assertEqual(claude_cli._extract_json('好的 {"content":"a"} 以上'), {"content": "a"})

    def test_garbage(self):
        self.assertIsNone(claude_cli._extract_json("没有 json"))
        self.assertIsNone(claude_cli._extract_json("[1,2]"))


class CallClaudeCliTests(unittest.TestCase):
    def _call(self, outputs, tool_choice="auto"):
        with mock.patch.object(claude_cli, "_run_claude", side_effect=outputs) as run:
            res = claude_cli.call_claude_cli(
                "sonnet", [{"role": "system", "content": "sys"}, {"role": "user", "content": "q"}],
                TOOLS, tool_choice, 5,
            )
        return res["choices"][0]["message"], run

    def test_final_answer(self):
        msg, _ = self._call(['{"content":"答案"}'])
        self.assertEqual(msg["content"], "答案")
        self.assertNotIn("tool_calls", msg)

    def test_tool_calls_become_openai_format(self):
        msg, _ = self._call(['{"tool_calls":[{"name":"search_uniques","arguments":{"keywords":["a"]}}]}'])
        fn = msg["tool_calls"][0]["function"]
        self.assertEqual(fn["name"], "search_uniques")
        self.assertEqual(json.loads(fn["arguments"]), {"keywords": ["a"]})

    def test_retry_then_fallback_to_raw_text(self):
        msg, run = self._call(["不是json", "还是不是"])
        self.assertEqual(run.call_count, 2)
        self.assertEqual(msg["content"], "还是不是")

    def test_required_hint_and_history_rendering(self):
        _, run = self._call(['{"content":"x"}'], tool_choice="required")
        self.assertIn("必须先调用至少一个工具", run.call_args[0][0])
        _, convo = claude_cli._render_messages([
            {"role": "user", "content": "q"},
            {"role": "assistant", "content": "", "tool_calls": [
                {"id": "c1", "type": "function", "function": {"name": "t", "arguments": "{}"}}]},
            {"role": "tool", "tool_call_id": "c1", "content": "结果"},
        ])
        self.assertIn("工具结果 id=c1", convo)
        self.assertIn('"name": "t"', convo)

    def test_is_claude_cli(self):
        self.assertTrue(claude_cli.is_claude_cli("claude-cli"))
        self.assertTrue(claude_cli.is_claude_cli(" Claude-CLI:// "))
        self.assertFalse(claude_cli.is_claude_cli("https://api.deepseek.com/v1"))
        self.assertFalse(claude_cli.is_claude_cli(""))


class P2fCliTests(unittest.TestCase):
    def test_unknown_tool_and_bad_json(self):
        with mock.patch("builtins.print") as pr:
            self.assertEqual(p2f_cli.main(["p2f_cli.py", "nope"]), 2)
            self.assertIn("未知工具", pr.call_args[0][0])
            self.assertEqual(p2f_cli.main(["p2f_cli.py", "search_uniques", "{bad"]), 2)

    def test_bad_argument_name_is_reported(self):
        with mock.patch("builtins.print") as pr:
            self.assertEqual(p2f_cli.main(["p2f_cli.py", "search_uniques", '{"query":"x"}']), 2)
            self.assertIn("参数错误", pr.call_args[0][0])


if __name__ == "__main__":
    unittest.main()
