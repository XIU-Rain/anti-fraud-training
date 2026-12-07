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
| 回执有截图 | ❌ 待人工 | 需在赛事平台完成上传后截图；提交包已就绪，命令见下 |
| 链接可打开 | ✅ 已通过 | 公网地址 <https://anti-fraud-training-ndgtnatr2nb57qmcpszuwj.streamlit.app/>；2026-12-07 用无登录会话实测可打开（7 页导航、3 个场景、Secrets 环境自检通过），无登录墙；截图归档 `_release/回执/公网验证_20261207/` |
| tag 可回溯 | ✅ | `git tag -n v1.1` / `git rev-list -n1 v1.1`；包体由该 tag 导出，`RELEASE.txt` 记录 commit 与 SHA-256 |
| A 能独立启动 | ✅ | 新环境按 README 5 步；105 个测试通过；断网下 7 个页面可打开（`scripts/d6_offline_check.py`） |

## B / C 分支核对结论

| 检查 | 结果 |
| --- | --- |
| `feat/b-knowledge` 相对 `develop` | 落后 0 / 领先 0，`git diff develop..feat/b-knowledge` 为空 → B 的内容已全部合入，无未合并提交 |
| `feat/c-data` 相对 `develop` | 同上，C 的函数与数据已全部合入 |
| 远端一致性 | 两个分支的远端 tip 与本地一致，无未推送提交 |
| D7-B / D7-C 交付物 | **未见**：无 `docs/content_changelog.md`、无 D7-C 交付说明/演示 CSV、`requirements.txt` 未固定版本 |

结论：B、C 两个分支"没有遗漏的旧工作"，但 **D7 当天的内容归档（D7-B）与数据清理/README/依赖固定（D7-C）尚未开工**，因此本提交包中的内容与依赖仍沿用 D6 状态。这两项列入"待 B/C 补齐"（见 `docs/HANDOVER.md` 遗留一节），不阻塞 A 线打包与自检，但会影响"赛后任何人拿到文件都能继续迭代"的完整度。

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
| 依赖固定 | ⚠️ 6 条均为 `>=` 范围，未固定版本（D7-C 待办） |
| README 四步 | 启动 / 建库 / 重置 / 测试命令齐全 |
| `v1.1` 标签 | 指向 HEAD |

另有：

- `python -m pytest -q` → **105 passed**（14.1s）。
- `python -m scripts.d6_offline_check` → 7 个页面全部 `[OK]`，断网聊天失败提示 7.9s 内可读。
- 内容抽查：`data/scenarios.json` 6 条、`data/knowledge.json` 12 张卡、`tests/gold.jsonl` 20 条、`prompts/` 4 个文件。
- `python scripts/check_content_claims.py` 5 处命中，逐条复核均为**误报**：`缩放 100%` 指浏览器缩放、`http://offline.invalid/v1` 是断网测试用的不可解析域名、README 里的 `share.streamlit.io` 是官方配置入口、"零风险"描述的是模拟环境而非效果承诺。不改文案。

## 复现提交包

```bash
python scripts/verify_release.py --tag v1.1
python scripts/build_submission.py --ref v1.1 \
  --backup "D:/yanzhaju/backup" "C:/Users/35719/Documents/验诈局_提交备份_20261207"
```

`build_submission.py` 用 `git archive` 导出 tag 快照，因此包内**不含** `.git`、`.env`、`data/app.db`、`__pycache__`、`.venv`，也不含任何未提交改动。

## 人工待办（3 项）

1. 在赛事平台按"项目名_赛道_队长_日期"上传提交包，**至少提前 2 小时**；上传成功后截图回执。
2. 用无痕窗口打开部署链接与提交包内 README，确认无需登录即可访问，截图留档。
3. 把 `_release/` 下的 zip、`.sha256`、`RELEASE.txt` 各复制一份到网盘与队长 U 盘（本机已完成本地 + D 盘两份）。
