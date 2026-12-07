# D7-A 提交清单（对照计划书 §3.3 十项）

> 版本：v1.1 ｜ 日期：2026-12-07 ｜ 负责人：A（XIU-Rain）
> 结论：**8 项通过 / 1 项部分通过 / 1 项待人工**（2026-12-07 更新：公网部署与匿名访问已通过）。未通过项不影响提交包本身，但必须在赛事平台提交时由人工补截图。

| # | 检查项 | 状态 | 证据 / 说明 |
| --- | --- | --- | --- |
| 1 | 链接权限（无痕模式可打开） | ✅ | 已部署：<https://anti-fraud-training-ndgtnatr2nb57qmcpszuwj.streamlit.app/>；2026-12-07 用无登录会话实测可打开（7 页导航、3 个场景、Secrets 自检通过），无登录墙；截图已归档到交付目录 `回执/公网验证_20261207/`（01 首屏 / 02 对话 / 03 复盘 + 05—09 扩展页；现有 zip 为补齐前构建，不含回执）；手机 4G 未测（负责人决定不补） |
| 2 | 演示账号（能登录、有 2 条记录） | ✅ | `python scripts/reset_demo.py --yes` 已执行：`?u=d3a000000001` → 昵称「游客-d3a000」，2 条已出分记录（96 / 86） |
| 3 | 主流程（大厅→对话→复盘→报告→再练） | ✅ | `python -m pytest -q` 105 passed；`scripts/d6_offline_check.py` 7 个页面 AppTest 全通过（实连 LLM 未验证，本机无 Key） |
| 4 | 断网兜底（本地版 + 录屏） | ⚠️ 部分 | 本地版断网可用（7 页 + 聊天失败提示 7.9s）；**录屏 MP4 仍为 D6 遗留，未录制** |
| 5 | 密钥（仓库与提交包无 Key、无 .env） | ✅ | `verify_release.py`：密钥 0 命中、禁止入库 0 命中；包由 `git archive` 导出，不含 .env |
| 6 | 隐私（无真名/学号/手机号；排行榜匿名） | ✅ | `verify_release.py` 隐私检查 0 命中；排行榜只显示匿名昵称 |
| 7 | 内容安全（无真实账号/链接；无诈骗步骤；有求助渠道） | ✅ | 训练场景/对话无真实账号或可点击链接；`check_content_claims.py` 22 处命中中，3 处为 `docs/content_sources.md` 的官方来源 URL（仅溯源），其余 19 处为浏览器缩放 100%、断网测试域名、README/交付说明中的部署地址等误报；求助渠道见 README 免责声明与每局 debrief |
| 8 | 文件命名（项目名_赛道_队长_日期） | ✅ | `验诈局_反诈教育_队长XIU-Rain_20261207_v1.1.zip`，版本号在包名与 `RELEASE.txt` 中 |
| 9 | README（5 步内启动；有重置命令） | ✅ | 启动 5 步、`python -m scripts.init_db`、`python scripts/reset_demo.py --yes`、`python -m pytest -q` 均在 README |
| 10 | 回执（提交截图/邮件回执已保存） | ❌ 待人工 | 本地无赛事平台入口；上传后需截图并存入交付目录 `回执/` |

> 2026-12-07 补充（本轮只改桌面交付目录，未改版本号；随后已推送 GitHub `main`）：`docs/content_changelog.md`、`docs/content_sources.md`、`docs/demo_sessions.csv` 已补齐；`requirements.txt` 已固定版本；README 已加备份/恢复；另新增 `docs/risk_taxonomy.md`、`docs/calibration.md`、`docs/人工待办清单.md`，并修正 D3-B 的旧命令/旧测试数。现有 `v1.1` zip 是补齐前构建的，重新出包后才会带上这些文件。

## 提交前最后 10 分钟动作

```bash
python scripts/verify_release.py --tag v1.1      # 期望 FAIL 0
python -m pytest -q                              # 期望 105 passed
python scripts/reset_demo.py --yes               # 恢复演示账号（2 条记录）
python scripts/build_submission.py --ref v1.1    # 重新出包（如代码有变）
```

## 上传信息模板

| 字段 | 值 |
| --- | --- |
| 项目名 | 验诈局 · 反诈情景模拟训练 |
| 赛道 | 反诈教育（以赛事实际赛道名为准） |
| 队长 | XIU-Rain |
| 提交日期 | 2026-12-07 |
| 版本 | v1.1（tag `v1.1`，commit 见 `RELEASE.txt`） |
| 包体 | `验诈局_反诈教育_队长XIU-Rain_20261207_v1.1.zip` |
| 校验 | 同名 `.sha256`；`certutil -hashfile <包名>.zip SHA256` |
