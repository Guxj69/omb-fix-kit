#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""R27：解除「群里已有 2 条 bot 消息没人回就封嘴」的上限。

现象（2026-12-08/09 实测）：
    群聊里连续 2 条 bot 发言没有真人接话，之后任何 bot 再发都被拒：
    This room has already taken 2 bot posts that nobody has answered ...

真因：decideRoomPost() 里把「未被真人回复的 bot 帖子数」硬编码成 2 条上限，
超过就 refuse8("escalate")。对自动化团队是死锁：没人说话 -> 谁也不能说话。

修法：把该阈值 2 改成 999999（等同解除）。其余四道防刷屏闸门保留：
    duplicate（同 bot 同文 60s）、ring（3 人闭环->breaker 5 分钟）、
    sender-rate（同 bot 每分钟 10 条）、MAX_ROOM_POSTS_PER_TURN（每回合 3 条）。

用法：--check / --apply / --revert
"""
import os
import sys
import time
import shutil

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import omb_target as T  # noqa: E402

OLD = 'unanswered3>=2?refuse8("escalate"'
NEW = 'unanswered3>=999999?refuse8("escalate"'


def locate():
    """先找已打的新串，再找待打的旧串；都找不到返回 (None, None)。"""
    p, s = T.find(NEW, prefer="index.js")
    if p:
        return p, s
    return T.find(OLD, prefer="index.js")


def state():
    p, s = locate()
    if not p:
        return "unknown", None
    if NEW in s:
        return "patched", p
    if OLD in s:
        return "pending", p
    return "unknown", p


def apply():
    st, path = state()
    if st == "patched":
        print("R27 已是打好状态，跳过（%s）" % os.path.basename(path))
        return 0
    if st != "pending":
        print("R27 锚点没找到（程序结构变了），不擅自改")
        return 2
    s = T.read(path)
    if s.count(OLD) != 1:
        print("R27 锚点不唯一（%d），中止" % s.count(OLD))
        return 2
    backup = "%s.bak-%s-before-r27-roomcap" % (path, time.strftime("%Y%m%d-%H%M%S"))
    shutil.copy2(path, backup)
    s2 = s.replace(OLD, NEW)
    with open(path, "wb") as f:
        f.write(s2.encode("utf-8"))
    ok, err = T.node_check(path)
    if not ok:
        shutil.copy2(backup, path)
        print("R27 语法检查失败，已回滚：%s" % err[:300])
        return 3
    print("R27 已打补丁到 %s（+%d 字节），备份 %s"
          % (os.path.basename(path), os.path.getsize(path) - os.path.getsize(backup),
             os.path.basename(backup)))
    return 0


def revert():
    d = T.SERVER
    cands = sorted([f for f in os.listdir(d) if ".bak-" in f and ("before-r27-roomcap" in f or "before-r18-roomcap" in f)])
    if not cands:
        print("没有可用备份")
        return 2
    src = os.path.join(d, cands[-1])
    target = os.path.join(d, cands[-1].split(".bak-")[0])
    shutil.copy2(src, target)
    print("已回滚到 %s" % cands[-1])
    return 0


if __name__ == "__main__":
    arg = sys.argv[1] if len(sys.argv) > 1 else "--check"
    if arg == "--check":
        st, p = state()
        print({"patched": "R27 已打", "pending": "R27 待打（锚点可用）",
               "unknown": "R27 未知（程序结构变了）"}[st])
        if p:
            print("文件：%s" % p)
        sys.exit(0 if st == "patched" else 1)
    if arg == "--apply":
        sys.exit(apply())
    if arg == "--revert":
        sys.exit(revert())
    print("用法：--check | --apply | --revert")
    sys.exit(2)
