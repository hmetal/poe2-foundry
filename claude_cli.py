"""Claude Code CLI 后端：把本机已登录的 `claude -p` 当作 OpenAI 兼容模型使用（无需 API Key）。

用法：在设置中心把 Base URL 填成 `claude-cli`（或 `claude-cli://`），Model 填 `sonnet` / `opus` /
`haiku` 或完整模型名，API Key 留空。

实现：把 messages + tools 渲染成一段文本提示，让 Claude 只输出一个 JSON：
  {"tool_calls":[{"name":..., "arguments":{...}}, ...]}  或  {"content":"..."}
再还原成 OpenAI chat.completions 的响应结构，所以 Agent 循环与多专家模式无需改动。
"""
from __future__ import annotations

import json
import re
import shutil
import subprocess
import uuid

CLAUDE_CLI_PREFIX = "claude-cli"
CLAUDE_CLI_MODELS = ["sonnet", "opus", "haiku"]

PROTOCOL = """\
【输出协议——必须严格遵守】
你现在通过一个文本接口工作，可用工具见下方「工具列表」。你的整个回复只能是一个 JSON 对象，不要有任何 JSON 之外的文字或代码围栏：
- 需要查库/调用工具时：{"tool_calls":[{"name":"工具名","arguments":{...}}]}（可一次并发多个工具）
- 已有足够信息、给用户最终答复时：{"content":"最终回答（Markdown 文本）"}
规则：不要自行执行任何命令或读文件，只能通过上述 JSON 调用「工具列表」里的工具；工具结果会在下一轮以 [工具结果] 给出。"""


def is_claude_cli(base_url: str) -> bool:
    return (base_url or "").strip().lower().startswith(CLAUDE_CLI_PREFIX)


def _render_tools(tools: list) -> str:
    lines = []
    for t in tools or []:
        fn = t.get("function", t)
        lines.append(
            f"- {fn.get('name')}: {fn.get('description', '')}\n  参数 JSON Schema: "
            + json.dumps(fn.get("parameters", {}), ensure_ascii=False)
        )
    return "\n".join(lines)


def _render_messages(messages: list) -> tuple[str, str]:
    system_parts, convo = [], []
    for m in messages:
        role = m.get("role")
        content = m.get("content") or ""
        if isinstance(content, list):  # 多段 content
            content = "".join(p.get("text", "") for p in content if isinstance(p, dict))
        if role == "system":
            system_parts.append(content)
        elif role == "user":
            convo.append(f"[用户]\n{content}")
        elif role == "assistant":
            calls = m.get("tool_calls") or []
            if calls:
                shown = [
                    {
                        "id": c.get("id"),
                        "name": c["function"]["name"],
                        "arguments": json.loads(c["function"].get("arguments") or "{}"),
                    }
                    for c in calls
                ]
                convo.append("[你上一轮的工具调用]\n" + json.dumps(shown, ensure_ascii=False))
            if content:
                convo.append(f"[你上一轮的回复]\n{content}")
        elif role == "tool":
            convo.append(f"[工具结果 id={m.get('tool_call_id')}]\n{content}")
    return "\n\n".join(system_parts), "\n\n".join(convo)


def _extract_json(text: str) -> dict | None:
    text = (text or "").strip()
    text = re.sub(r"^```(?:json)?\s*|\s*```$", "", text)
    try:
        obj = json.loads(text)
        return obj if isinstance(obj, dict) else None
    except json.JSONDecodeError:
        pass
    start = text.find("{")
    while start != -1:  # 容错：前后夹杂文字时取第一个能解析的 JSON 对象
        depth = 0
        for i in range(start, len(text)):
            depth += {"{": 1, "}": -1}.get(text[i], 0)
            if depth == 0:
                try:
                    obj = json.loads(text[start : i + 1])
                    if isinstance(obj, dict):
                        return obj
                except json.JSONDecodeError:
                    pass
                break
        start = text.find("{", start + 1)
    return None


def _run_claude(prompt: str, model: str, timeout: float) -> str:
    exe = shutil.which("claude")
    if not exe:
        raise RuntimeError("未找到 claude 命令，请先安装并登录 Claude Code（https://claude.com/claude-code）")
    cmd = [
        exe, "-p", "--output-format", "json",
        "--tools", "",                      # 禁用全部内置工具，只当纯文本模型
        "--no-session-persistence",
        "--disable-slash-commands",
        "--strict-mcp-config",
        "--setting-sources", "",            # 不加载用户/项目配置与 CLAUDE.md
        "--system-prompt", "你是一个只输出 JSON 的 PoE2 助手后端。",
    ]
    if model and model.lower() not in ("claude", "default"):
        cmd += ["--model", model]
    try:
        proc = subprocess.run(
            cmd, input=prompt, capture_output=True, text=True, encoding="utf-8", timeout=timeout
        )
    except subprocess.TimeoutExpired as e:
        raise RuntimeError(
            f"请求超时（{timeout}s 内 Claude 没有返回），可在 设置中心 → 模型与 API 调大 request_timeout_sec"
        ) from e
    if proc.returncode != 0:
        raise RuntimeError(f"claude 命令失败 (exit {proc.returncode}): {(proc.stderr or proc.stdout)[:800]}")
    try:
        out = json.loads(proc.stdout)
    except json.JSONDecodeError as e:
        raise RuntimeError(f"claude 输出无法解析: {proc.stdout[:500]}") from e
    if out.get("is_error"):
        raise RuntimeError(f"claude 返回错误: {out.get('result')}")
    return out.get("result") or ""


def call_claude_cli(model: str, messages: list, tools: list, tool_choice: str, timeout: float) -> dict:
    system, convo = _render_messages(messages)
    must_tool = tool_choice == "required"
    prompt = (
        f"{system}\n\n{PROTOCOL}\n"
        + ("本轮必须先调用至少一个工具（输出 tool_calls），不得直接回答。\n" if must_tool else "")
        + f"\n【工具列表】\n{_render_tools(tools)}\n\n【对话】\n{convo}\n\n现在输出你的 JSON："
    )
    obj, text = None, ""
    for attempt in range(2):
        text = _run_claude(prompt, model, timeout)
        obj = _extract_json(text)
        if obj and (obj.get("tool_calls") or "content" in obj):
            break
        prompt += "\n\n（上次输出不是合法协议 JSON，请只输出 {\"tool_calls\":[...]} 或 {\"content\":\"...\"}。）"
        obj = None
    if obj is None:  # 兜底：把原文当作最终回答
        obj = {"content": text}

    msg: dict = {"role": "assistant", "content": obj.get("content") or ""}
    calls = obj.get("tool_calls") or []
    if calls:
        msg["tool_calls"] = [
            {
                "id": f"call_{uuid.uuid4().hex[:12]}",
                "type": "function",
                "function": {
                    "name": c.get("name", ""),
                    "arguments": json.dumps(c.get("arguments") or {}, ensure_ascii=False),
                },
            }
            for c in calls
            if isinstance(c, dict)
        ]
    return {"choices": [{"index": 0, "message": msg, "finish_reason": "tool_calls" if calls else "stop"}]}
