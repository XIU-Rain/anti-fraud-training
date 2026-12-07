# D7-A 交付说明（提交、回执与备份）

> 对应《验诈局·一周详细执行计划书》D7-A / 2026-12-07（v1.1 文档更新）。A 线交付，B/C 分支已核对。

## 交付物

| 文件 | 说明 |
| --- | --- |
| `docs/D7-A_提交清单.md` | 对照计划书 §3.3「提交前 10 项检查」的逐项结论与证据 |
| `docs/HANDOVER.md` | 交接文档：环境/运行/数据/账号/备份/遗留 |
| `docs/D7-A_复盘.md` | 30 分钟复盘：保留、砍掉、赛后第一件事 |
| `docs/D7-A_群公告.md` | 提交完成公告（含待填的备份位置与紧急联系人） |
| `scripts/verify_release.py` | 发布自检：密钥、禁止入库、工作区、隐私、依赖、README、tag，共 8 项 |
| `scripts/build_submission.py` | 用 `git archive` 从 tag 生成干净提交包 + SHA-256 + `RELEASE.txt` |
| 提交包 | `_release/验诈局_反诈教育_队长XIU-Rain_20261207_v1.1.zip`（仓库外，含 `RELEASE.txt` / `.sha256`） |
| `v1.1` 标签 | 打在发布 commit 上，可回溯到唯一的树 |
| 回执截图 | **待人工**：计划书要求"提交后截图回执"，本地无赛事平台入口 |

## 验收对照（D7-A 四条）

| 验收项 | 状态 | 证据 / 说明 |
| --- | --- | --- |
| 回执有截图 | ❌ 待人工 | 需在赛事平台完成上传后截图；补齐前提交包已就绪，重新出包后再上传，命令见下 |
| 链接可打开 | ✅ 已通过 | 公网地址 <https://anti-fraud-training-ndgtnatr2nb57qmcpszuwj.streamlit.app/>；2026-12-07 用无登录会话实测可打开（7 页导航、3 个场景、Secrets 环境自检通过），无登录墙；截图归档 `回执/公网验证_20261207/`（手机 4G 未测，负责人决定不补） |
| tag 可回溯 | ✅ | `git tag -n v1.1` / `git rev-list -n1 v1.1`；包体由该 tag 导出，`RELEASE.txt` 记录 commit 与 SHA-256 |
| A 能独立启动 | ✅ | 新环境按 README 5 步；105 个测试通过；断网下 7 个页面可打开（`scripts/d6_offline_check.py`） |

## B / C 分支核对结论

| 检查 | 结果 |
| --- | --- |
| `feat/b-knowledge` 相对 `develop` | 落后 0 / 领先 0，`git diff develop..feat/b-knowledge` 为空 → B 的内容已全部合入，无未合并提交 |
| `feat/c-data` 相对 `develop` | 同上，C 的函数与数据已全部合入 |
| 远端一致性 | 本轮补齐提交已推送 GitHub `main`；`develop` 与 tag `v1.1` 仍指向 `2d21f4e` |
| D7-B / D7-C 交付物 | **已补齐并推送 GitHub `main`**：`docs/content_changelog.md`、`docs/content_sources.md`、`docs/demo_sessions.csv`；`requirements.txt` 已固定版本；README 已加备份/恢复。现有 v1.1 zip 为补齐前构建，需重新出包；上述文件已推送 GitHub `main`。 |

结论：B、C 分支没有遗漏的旧工作。D7-B 的内容归档/来源说明与 D7-C 的依赖固定、演示 CSV、README 备份恢复，已在 `yanzhaju-v1.1` 补齐并推送 GitHub `main`；另补 `docs/risk_taxonomy.md`（标签口径）、`docs/calibration.md`（真实模型验收方法）、`docs/人工待办清单.md`，并修正 D3-B 的旧命令/旧测试数。本轮已推送 GitHub `main`，但未重新出包，现有 v1.1 zip 仍是补齐前状态；重新出包后，这两项即可从“待 B/C 补齐”移出。

## 最终 Review 记录（可复跑）

```bash
python scripts/verify_release.py --tag v1.1
```

| 检查项 | 结果 |
| --- | --- |
| git 跟踪文件 | 110 个 |
| 工作区 | 提交后干净 |
| 密钥扫描（sk- / api_key / password） | 0 命中 |
| 禁止入库（.env / *.db / secrets.toml / `__pycache__`） | 0 命中 |
| 隐私（`data/app.db` 昵称与对话） | 手机号 / 邮箱 / 身份证号 0 命中 |
| 依赖固定 | ✅ 6 条已固定为 `==`（2026-12-07 补齐；在 git 仓库根目录重跑 `verify_release.py` 时应无此 WARN） |
| README 四步 | 启动 / 建库 / 重置 / 测试命令齐全 |
| `v1.1` 标签 | 指向 HEAD |

另有：

- `python -m pytest -q` → **105 passed**（15.4s）。
- `python -m scripts.d6_offline_check` → 7 个页面全部 `[OK]`，断网聊天失败提示 7.9s 内可读。
- 内容抽查：`data/scenarios.json` 6 条、`data/knowledge.json` 12 张卡、`tests/gold.jsonl` 20 条、`prompts/` 4 个文件。
- `python scripts/check_content_claims.py` 共 22 处命中：3 处是 `docs/content_sources.md` 的官方来源链接（D7-B 新增，仅用于溯源）；其余 19 处为误报（浏览器缩放 100%、`http://offline.invalid/v1` 断网测试域名、README/交付说明中的部署与 GitHub 地址、"零风险"指模拟环境）。训练场景/对话本身没有真实账号或可点击链接；不改文案，报告 JSON 不入库。

## 复现提交包

```bash
python scripts/verify_release.py --tag v1.1
python scripts/build_submission.py --ref v1.1 \
  --backup "D:/yanzhaju/backup" "C:/Users/35719/Documents/验诈局_提交备份_20261207"
```

`build_submission.py` 用 `git archive` 导出 tag 快照，因此包内**不含** `.git`、`.env`、`data/app.db`、`__pycache__`、`.venv`，也不含任何未提交改动。

## 剩余人工待办（2 项）

1. 在赛事平台按"项目名_赛道_队长_日期"上传提交包，**至少提前 2 小时**；上传成功后截图回执。
2. 把 `_release/` 下的 zip、`.sha256`、`RELEASE.txt` 各复制一份到网盘与队长 U 盘。当前本机 `_release` 已有 v1.1；`D:\yanzhaju\backup` 仍只有 v1.0，v1.1 需补复制；网盘/U 盘尚未上传。
