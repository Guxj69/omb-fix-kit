# OMB 补丁仓库（omb-fix-kit）

OpenMausBot（OMB）是整包覆盖升级的：每次升级都会把 `resources/server/index.js` 换回官方版，
手工打的补丁全部丢失。本仓库保存**与版本无关的补丁脚本**，配合本机修复包
`E:\workbuddy\2026-11-23-20-22-04\fix-kit`（repair_all.py + guard.py）实现：

1. 守护每轮体检，发现补丁不在 → 自动重打 → 自动重启 OMB；
2. 锚点对不上（OMB 改了结构）→ 不硬改，写失配清单并叫醒泰山人工适配。

## 补丁清单

| 编号 | 脚本 | 作用 | 依赖锚点 |
|---|---|---|---|
| R27 | `patches/patch_room_cap.py` | 解除「群内连续 2 条 bot 消息无人回复即封嘴」 | `unanswered3>=2?refuse8("escalate"` |
| R28 | `patches/patch_retry5.py` | 失败自动重试 1 次 → 5 次（routine 与群内补发各 5 次） | `run8.retried!==void 0?!1:(run8.status="queued"` 等 3 处 |

## 用法

```bat
python patches\patch_room_cap.py --check   :: 0=已打 1=待打 2=锚点没命中
python patches\patch_room_cap.py --apply
python patches\patch_room_cap.py --revert
```

`patches/omb_target.py` 是共用的定位器：在 OMB 安装目录的 server 下按大小降序找 js，
支持 chunk 拆分后的多文件定位，并做 `node --check` 语法校验，写坏自动回滚。

## 闭环：坏了要知道、要自动恢复、恢复不了要叫人

这是本仓库存在的真正理由。以前是「头痛医头」：补丁丢了没人知道，等老板发现功能不对才手工重打。
现在把补丁交给守护（`fix-kit\guard.py`），一圈跑完四件事：

| 情况 | 守护动作 | 人会看到什么 |
|---|---|---|
| 补丁在位 | 什么都不做 | `guard.py --status` 显示「R27 群聊上限：在位」 |
| 升级后补丁丢了 | 自动重打 → 备份 → 重启 OMB → **通知泰山复验** | 通知（30 分钟限流）+ `需要重启OMB.txt`（重启忙时） |
| 锚点认不出来 | **不硬改**，写 `hermes补丁升级后失配.txt` → 叫醒泰山 | 失配清单（含项目名、原因、处理办法） |
| 补丁脚本本身被删/被改 | 记为阻塞项（blocking），不再静默 | 体检红项 + 失配清单 |

守护监视的不只是 bundle，还包括这两个补丁脚本自身（按内容 sha256）：脚本没了等于「修不了」，
这种情况必须让人知道，不能只报「一切正常」。

## 与版本的关系

- 补丁认的是**代码形状**，不是版本号。`0.1.198`（单文件 8.4 MB）与 `0.1.199`（7.73 MB）锚点相同，均可用。
- OMB 改了这三处结构 → `--check` 返回 2（锚点没命中），守护写失配清单，**不会改坏文件**。
  人工只需改 `patch_room_cap.py` / `patch_retry5.py` 里的 `OLD`/`NEW` 字符串，`--check` 通过即可。
- 详细锚点全文见 `docs/版本对应表.md`。

## 版本对应表

见 `docs/版本对应表.md`。**每次 OMB 升级后由守护自动验证并记录**；若某版本锚点失效，
表里会留下「需人工适配」的记录。

## 原则

- 不改 asar，不改官方安装包签名；只改 `resources/server/*.js` 文本，改前自动备份。
- 不硬改：锚点命中数不等于 1 就中止，绝不"猜着改"。
- 改完必须重启 OMB 才生效（脚本只落盘，重启由 guard.py 负责）。
