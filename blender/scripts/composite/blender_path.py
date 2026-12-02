# -*- coding: utf-8 -*-
"""定位 Blender 可执行文件 —— **不写死任何本机路径**。

查找顺序：
  1. 调用方传入的 explicit（--blender）
  2. 环境变量 BLENDER / BLENDER_EXE
  3. PATH 里的 blender
  4. 各平台常见安装目录（**通配扫描**，不假定版本号）

返回 None 表示没找到 —— 调用方应明确报错，不要静默失败。
"""
import glob
import os
import shutil
import sys

_WIN = [
    r"C:\Program Files\Blender Foundation\Blender*\blender.exe",
    r"C:\Program Files (x86)\Blender Foundation\Blender*\blender.exe",
    r"C:\Program Files\Steam\steamapps\common\Blender\blender.exe",
    r"C:\Program Files (x86)\Steam\steamapps\common\Blender\blender.exe",
    r"D:\Program Files\Blender Foundation\Blender*\blender.exe",
    r"D:\Program Files (x86)\Steam\steamapps\common\Blender\blender.exe",
    r"D:\Steam\steamapps\common\Blender\blender.exe",
    r"E:\Steam\steamapps\common\Blender\blender.exe",
    r"F:\Steam\steamapps\common\Blender\blender.exe",
]
_MAC = [
    "/Applications/Blender.app/Contents/MacOS/Blender",
    "/Applications/Blender*/Blender.app/Contents/MacOS/Blender",
]
_NIX = [
    "/usr/bin/blender", "/usr/local/bin/blender", "/snap/bin/blender",
    "/opt/blender*/blender", os.path.expanduser("~/blender*/blender"),
]


def find_blender(explicit=None):
    if explicit:
        return explicit if os.path.exists(explicit) else None
    env = os.environ.get("BLENDER") or os.environ.get("BLENDER_EXE")
    if env and os.path.exists(env):
        return env
    which = shutil.which("blender") or shutil.which("blender.exe")
    if which:
        return which
    if sys.platform.startswith("win"):
        pats = _WIN
    elif sys.platform == "darwin":
        pats = _MAC
    else:
        pats = _NIX
    hits = []
    for p in pats:
        hits += glob.glob(p)
    if not hits:
        return None

    def key(path):
        digits = "".join(ch if ch.isdigit() else " " for ch in path).split()
        return [int(x) for x in digits] or [0]

    hits.sort(key=key)
    return hits[-1]


if __name__ == "__main__":
    print(find_blender() or "未找到 Blender —— 用 --blender <路径> 显式指定，或设环境变量 BLENDER")
