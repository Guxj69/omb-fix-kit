# OMB 补丁仓库（omb-fix-kit）

OpenMausBot（OMB）是整包覆盖升级的：每次升级都会把 `resources/server/index.js` 换回官方版，
手工打的补丁全部丢失。本仓库保存**与版本无关的补丁脚本**，配合本机修复包
`E:\workbuddy\2026-11-23-20-22-04\fix-kit`（repair_all.py + guard.py）实现：

1. 守护每轮体检，发现补丁不在 → 自动重打 → 自动重启 OMB；
2. 锚点对不上（OMB 改了结构）→ 不硬改，写失配清单并叫醒泰山人工适配。

## 补丁清单

| 编号 | 脚本 | 作用 | 依赖锚点 |
|---|---|---|---|
| R18 | `patches/patch_room_cap.py` | 解除「群内连续 2 条 bot 消息无人回复即封嘴」 | `unanswered3>=2?refuse8("escalate"` |
| R19 | `patches/patch_retry5.py` | 失败自动重试 1 次 → 5 次（routine 与群内补发各 5 次） | `run8.retried!==void 0?!1:(run8.status="queued"` 等 3 处 |

## 用法

```bat
python patches\patch_room_cap.py --check   :: 0=已打 1=待打 2=锚点没命中
python patches\patch_room_cap.py --apply
python patches\patch_room_cap.py --revert
```

`patches/omb_target.py` 是共用的定位器：在 OMB 安装目录的 server 下按大小降序找 js，
支持 chunk 拆分后的多文件定位，并做 `node --check` 语法校验，写坏自动回滚。

## 版本对应表

见 `docs/版本对应表.md`。**每次 OMB 升级后由守护自动验证并记录**；若某版本锚点失效，
表里会留下「需人工适配」的记录。

## 原则

- 不改 asar，不改官方安装包签名；只改 `resources/server/*.js` 文本，改前自动备份。
- 不硬改：锚点命中数不等于 1 就中止，绝不"猜着改"。
- 改完必须重启 OMB 才生效（脚本只落盘，重启由 guard.py 负责）。
