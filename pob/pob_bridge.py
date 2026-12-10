#!/usr/bin/env python3
"""把 Path of Building PoE2 当作计算引擎：输入 POB 构筑码或 XML，输出 DPS / 生命 / 抗性等面板数值。

    python3 pob/pob_bridge.py --doctor                    # 检查环境
    python3 pob/pob_bridge.py build.xml                   # 构筑 XML 文件
    python3 pob/pob_bridge.py 'eNrtP...'                  # POB 分享码（zlib+base64url）
    python3 pob/pob_bridge.py --all build.xml             # 输出全部 600+ 项数值

依赖（本机）：luajit、luautf8、一份 PathOfBuilding-PoE2 源码。
    POB2_DIR        PoB2 目录，默认 ../PathOfBuilding-PoE2（与本仓库同级）
    LUAJIT          luajit 可执行文件，默认从 PATH 找
    P2F_LUA_CPATH   luautf8 所在 cpath，默认 ~/.luarocks-p2f/lib/lua/5.1/?.so
"""
from __future__ import annotations

import base64
import json
import os
import shutil
import subprocess
import sys
import tempfile
import zlib
from pathlib import Path

HERE = Path(__file__).resolve().parent
DEFAULT_POB_DIR = HERE.parent.parent / "PathOfBuilding-PoE2"
DEFAULT_CPATH = str(Path.home() / ".luarocks-p2f" / "lib" / "lua" / "5.1" / "?.so")


def pob_dir() -> Path:
    return Path(os.environ.get("POB2_DIR") or DEFAULT_POB_DIR).expanduser().resolve()


def decode_build(text: str) -> str:
    """POB 分享码 → XML；已经是 XML 则原样返回。"""
    t = text.strip()
    if t.startswith("<"):
        return t
    raw = base64.b64decode(t.replace("-", "+").replace("_", "/") + "=" * (-len(t) % 4))
    return zlib.decompress(raw).decode("utf-8")


def doctor() -> dict:
    root = pob_dir()
    luajit = os.environ.get("LUAJIT") or shutil.which("luajit")
    cpath = os.environ.get("P2F_LUA_CPATH") or DEFAULT_CPATH
    cpath_file = Path(cpath.replace("?", "lua-utf8"))
    return {
        "pob2_dir": str(root), "pob2_found": (root / "src" / "HeadlessWrapper.lua").exists(),
        "luajit": luajit, "luajit_found": bool(luajit),
        "luautf8": str(cpath_file), "luautf8_found": cpath_file.exists(),
    }


def calc(build_text: str, dump_all: bool = False, timeout: float = 120) -> dict:
    env_check = doctor()
    if not env_check["pob2_found"]:
        return {"error": f"未找到 PoB2：{env_check['pob2_dir']}（设置 POB2_DIR）"}
    if not env_check["luajit_found"]:
        return {"error": "未找到 luajit（macOS: brew install luajit）"}
    if not env_check["luautf8_found"]:
        return {"error": "缺少 luautf8（luarocks --lua-dir=$(brew --prefix luajit) --lua-version=5.1 "
                         "--tree ~/.luarocks-p2f install luautf8）"}
    try:
        xml = decode_build(build_text)
    except Exception as e:
        return {"error": f"无法解码构筑码: {e}"}
    with tempfile.NamedTemporaryFile("w", suffix=".xml", delete=False, encoding="utf-8") as f:
        f.write(xml)
        xml_path = f.name
    env = dict(os.environ, POB2_DIR=str(pob_dir()),
               P2F_LUA_CPATH=os.environ.get("P2F_LUA_CPATH") or DEFAULT_CPATH)
    cmd = [env_check["luajit"], str(HERE / "pob_calc.lua"), xml_path] + (["--all"] if dump_all else [])
    try:
        proc = subprocess.run(cmd, cwd=pob_dir() / "src", env=env, stdin=subprocess.DEVNULL,
                              capture_output=True, text=True, encoding="utf-8", timeout=timeout)
    except subprocess.TimeoutExpired:
        return {"error": f"PoB2 计算超时（{timeout}s）"}
    finally:
        os.unlink(xml_path)
    out = proc.stdout.strip().splitlines()
    try:
        return json.loads(out[-1]) if out else {"error": f"PoB2 无输出: {proc.stderr[-500:]}"}
    except json.JSONDecodeError:
        return {"error": f"PoB2 输出无法解析: {proc.stdout[-300:]} {proc.stderr[-300:]}"}


def main(argv: list[str]) -> int:
    args = argv[1:]
    if not args or args[0] in ("-h", "--help"):
        print(__doc__)
        return 0
    if args[0] == "--doctor":
        print(json.dumps(doctor(), ensure_ascii=False, indent=2))
        return 0
    dump_all = "--all" in args
    args = [a for a in args if a != "--all"]
    src = args[0] if args else "-"
    if src == "-":
        text = sys.stdin.read()
    else:
        try:  # 分享码很长，Path.is_file 可能抛 "File name too long"
            is_file = len(src) < 1024 and Path(src).is_file()
        except OSError:
            is_file = False
        text = Path(src).read_text(encoding="utf-8") if is_file else src
    res = calc(text, dump_all)
    print(json.dumps(res, ensure_ascii=False))
    return 2 if "error" in res else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
