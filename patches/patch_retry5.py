#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""R28：失败重试 1 次 -> 5 次（含群内自动补发）。

现象（2026-12-08/09 实测）：
    routine 一次失败后只重排 1 次（requeueOnce 里 run8.retried 一旦有值就永久
    不再重排），第二次失败直接落 failedAfterRetry；群聊回合的自动补发
    （retryForRoom）也是「同一线程同一提问只补 1 次」。老板要求：不成功可重试 5 次，
    成功自然清零。

修法（两处，都是把「已重试过就放弃」换成独立计数器，上限 5）：
  B. requeueOnce()：`run8.retried!==void 0` -> `(run8.retries??0)>=5`，
     并在重排时 `run8.retries=(run8.retries??0)+1`。
     run8.retried 仍保留（startsAfresh / startPrompt / attempts 靠它判「重试起步」），
     新 run 没有 run8.retries 字段即天然从 0 起算；run 结束后对象不复用，等于成功清零。
  C. retryForRoom()：去重键从 threadId 换成 threadId+"#"+asked2，值改为次数，
     同一提问最多补发 5 次。
  D. 三处重试提示文案 "by itself, once:" -> "by itself again:"（次数已不止一次，
     原文失实）。可选，计数 3，找不到就跳过不算失败。

用法：--check / --apply / --revert
"""
import os
import sys
import time
import shutil

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import omb_target as T  # noqa: E402

B_OLD = ('||run8.retried!==void 0?!1:(run8.status="queued",run8.retried=cause,'
         'run8.retryAt=at9,')
B_NEW = ('||(run8.retries??0)>=5?!1:(run8.status="queued",'
         'run8.retries=(run8.retries??0)+1,run8.retried=cause,run8.retryAt=at9,')

C_OLD = ('if(roomRetries.get(threadId)===asked2)return report({retried:!0}),!0;'
         'roomRetries.set(threadId,asked2),')
C_NEW = ('let key2=threadId+"#"+asked2,tries2=roomRetries.get(key2)??0;'
         'if(tries2>=5)return report({retried:!0}),!0;roomRetries.set(key2,tries2+1),')

E_OLD = 'attempts:run8.retried!==void 0&&run8.status!=="queued"?2:1'
E_NEW = 'attempts:run8.status!=="queued"?(run8.retries??(run8.retried!==void 0?1:0))+1:1'

D_OLD = "by itself, once:"
D_NEW = "by itself again:"

MARK = "run8.retries"


def locate():
    """先找已打的新串，再找待打的旧串；都找不到返回 (None, None)。"""
    p, s = T.find(B_NEW, prefer="index.js")
    if p:
        return p, s
    return T.find(B_OLD, prefer="index.js")


def state():
    """逐处判定，允许"打了一半"（OMB 升级只冲掉其中一处也能补）。

    patched：B、C 都已是新串
    pending：任一处仍是旧串，且旧串/新串至少一边能定位（可补）
    unknown：新旧串都找不到 —— 官方改了这段代码，需要人重新适配
    """
    p, s = locate()
    if not p:
        return "unknown", None
    pairs = ((B_OLD, B_NEW), (C_OLD, C_NEW), (E_OLD, E_NEW))
    done = [new in s for _old, new in pairs]
    todo = [old in s for old, _new in pairs]
    if all(done) and not any(todo):
        return "patched", p
    if any(todo) and all(d or t for d, t in zip(done, todo)):
        return "pending", p
    return "unknown", p


def apply():
    st, path = state()
    if st == "patched":
        print("R28 已是打好状态，跳过（%s）" % os.path.basename(path))
        return 0
    if st != "pending":
        print("R28 锚点没找到（程序结构变了），不擅自改")
        return 2

    s = T.read(path)
    todo = [(o, n) for o, n in ((B_OLD, B_NEW), (C_OLD, C_NEW), (E_OLD, E_NEW)) if o in s]
    for old, _new in todo:
        n = s.count(old)
        if n != 1:
            print("R28 锚点不唯一（%d）：%s" % (n, old[:60]))
            return 2

    backup = "%s.bak-%s-before-r28-retry5" % (path, time.strftime("%Y%m%d-%H%M%S"))
    shutil.copy2(path, backup)

    s2 = s
    for old, new in todo:
        s2 = s2.replace(old, new)
    dcount = s2.count(D_OLD)
    if dcount == 3:
        s2 = s2.replace(D_OLD, D_NEW)

    with open(path, "wb") as f:
        f.write(s2.encode("utf-8"))
    ok, err = T.node_check(path)
    if not ok:
        shutil.copy2(backup, path)
        print("R28 语法检查失败，已回滚：%s" % err[:300])
        return 3
    print("R28 已打补丁到 %s（+%d 字节，文案改 %d 处），备份 %s"
          % (os.path.basename(path), os.path.getsize(path) - os.path.getsize(backup),
             dcount, os.path.basename(backup)))
    return 0


def revert():
    d = T.SERVER
    cands = sorted([f for f in os.listdir(d) if ".bak-" in f and ("before-r28-retry5" in f or "before-r19-retry5" in f)])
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
        print({"patched": "R28 已打", "pending": "R28 待打（锚点可用）",
               "unknown": "R28 未知（程序结构变了）"}[st])
        if p:
            print("文件：%s" % p)
        sys.exit(0 if st == "patched" else 1)
    if arg == "--apply":
        sys.exit(apply())
    if arg == "--revert":
        sys.exit(revert())
    print("用法：--check | --apply | --revert")
    sys.exit(2)
