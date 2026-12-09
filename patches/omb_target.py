# -*- coding: utf-8 -*-
"""补丁脚本共用的「找目标文件」工具（2026-12-09）。

背景：OMB 0.1.199 起程序主体不再是单个 index.js，而是
resources\\server\\ 下上百个 chunk-*.js。所有补丁脚本原先写死 index.js，
升级后一律报 unknown。这里改成按锚点在整个 server 目录里找文件。

只做定位，不改任何文件。
"""
import os
import subprocess

HOME = os.path.expanduser("~")
SERVER = os.path.join(HOME, "AppData", "Local", "Programs", "openmausbot",
                      "resources", "server")
INDEX = os.path.join(SERVER, "index.js")

# 本机 node 不在 PATH 上，按已知位置找
NODE_CANDIDATES = [
    os.path.join(HOME, ".workbuddy", "binaries", "node", "versions", "22.23.4-6", "node.exe"),
    os.path.join(HOME, ".workbuddy", "binaries", "node", "versions", "24.14.0", "node.exe"),
    os.path.join(HOME, "AppData", "Local", "Programs", "DeepSeek Harness", "resources",
                 "runtime", "primary-runtime", "dependencies", "node", "bin", "node.exe"),
    os.path.join(HOME, "AppData", "Local", "Programs", "LM Studio", "resources", "app",
                 ".webpack", "bin", "node.exe"),
]


def node_exe():
    """返回可用的 node 可执行文件路径；找不到返回 None。"""
    import shutil as _sh
    p = _sh.which("node")
    if p:
        return p
    for c in NODE_CANDIDATES:
        if os.path.exists(c):
            return c
    base = os.path.join(HOME, ".workbuddy", "binaries", "node", "versions")
    if os.path.isdir(base):
        for d in sorted(os.listdir(base), reverse=True):
            c = os.path.join(base, d, "node.exe")
            if os.path.exists(c):
                return c
    return None


def js_files():
    """server 目录下全部 .js（含 index.js），按大小降序，大文件优先。"""
    try:
        names = [f for f in os.listdir(SERVER) if f.endswith(".js")]
    except Exception:
        return []
    out = []
    for f in names:
        p = os.path.join(SERVER, f)
        try:
            out.append((os.path.getsize(p), p))
        except Exception:
            pass
    out.sort(reverse=True)
    return [p for _s, p in out]


def read(p):
    with open(p, "rb") as f:
        return f.read().decode("utf-8", "replace")


def find(anchor, prefer=None, need_unique=True):
    """在 server 目录里找含 anchor 的文件。返回 (path, text)；找不到 (None, None)。"""
    if prefer:
        p = os.path.join(SERVER, prefer)
        if os.path.exists(p):
            t = read(p)
            if anchor in t:
                return p, t
    hits = []
    for p in js_files():
        try:
            t = read(p)
        except Exception:
            continue
        n = t.count(anchor)
        if n:
            hits.append((n, p, t))
    if not hits:
        return None, None
    hits.sort(reverse=True)
    n, p, t = hits[0]
    return p, t


def find_all(anchor):
    """返回 [(count, path)]，用于诊断。"""
    out = []
    for p in js_files():
        try:
            t = read(p)
        except Exception:
            continue
        n = t.count(anchor)
        if n:
            out.append((n, p))
    out.sort(reverse=True)
    return out


def locate_plan(plan_fn, marker=None):
    """在 server 目录里找「plan_fn(text) 认得出来」的那个文件。

    plan_fn(text) -> (state, new_text)，state ∈ patched/pending/unknown。
    返回 (path, text, state, new_text)；全都不认得返回 (None, None, "unknown", None)。
    marker: 可选，先按这个字符串筛出候选，减少读取量。
    """
    cands = js_files()
    if marker:
        narrowed = []
        for p in cands:
            try:
                if marker in read(p):
                    narrowed.append(p)
            except Exception:
                pass
        if narrowed:
            cands = narrowed
    for p in cands:
        try:
            t = read(p)
        except Exception:
            continue
        try:
            st, new = plan_fn(t)
        except Exception:
            continue
        if st in ("patched", "pending"):
            return p, t, st, new
    return None, None, "unknown", None


def node_check(path):
    """用 node --check 做语法粗检。找不到 node 时返回 (True, 'node not found')。"""
    node = node_exe()
    if not node:
        return True, "node not found (skipped)"
    r = subprocess.run([node, "--check", path], capture_output=True, text=True,
                       encoding="utf-8", errors="replace")
    return r.returncode == 0, (r.stderr or r.stdout or "").strip()
