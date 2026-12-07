# HANDOVER · 验诈局 v1.1

> 交接对象：赛后接手的人 / 下一届队友 / 指导教师
> 交接时间：2026-12-07 ｜ 版本：v1.1 ｜ 仓库：<https://github.com/XIU-Rain/anti-fraud-training>

## 1. 这是什么

「验诈局」是一个反诈情景模拟训练 Web 应用：大模型扮演"模拟骗子"，学生在虚构场景里多轮对话，结束后自动生成逐句复盘——证据高亮、四维评分（识别 30 / 应对 40 / 效率 20 / 完成 10）、风险等级与 3 条改进建议。

技术栈：Python 3.11+、Streamlit、SQLite、OpenAI 兼容接口、Plotly。无前端构建、无外部服务依赖（除 LLM）。

## 2. 五分钟跑起来

```powershell
git clone git@github.com:XIU-Rain/anti-fraud-training.git
cd anti-fraud-training
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env        # 填 LLM_API_KEY / LLM_BASE_URL / LLM_MODEL
python -m scripts.init_db          # 建表
streamlit run app.py               # http://localhost:8501
```

`.env` 三个变量：

```ini
LLM_API_KEY=...
LLM_BASE_URL=https://api.deepseek.com/v1   # 必须带 /v1
LLM_MODEL=deepseek-chat
```

密钥只放 `.env` 或 Streamlit Secrets，`*.db`、`.env`、`__pycache__` 已在 `.gitignore` 中。仓库内**没有**任何 Key。

## 3. 数据与演示账号

- 数据库：`data/app.db`（SQLite，**不入库**，可随时重建）。
- 重建空库：`python -m scripts.init_db`。
- 演示账号（2 条已出分记录）：`python scripts/reset_demo.py --yes`，然后打开 <http://localhost:8501/?u=d3a000000001>（昵称「游客-d3a000」，96 / 86 分）。
- 生成 20 局效果数据（成长报告/排行榜用）：`python scripts/seed_demo.py --reset`。
- 清理历史昵称：`python -m scripts.cleanup_legacy_users`（预览）/ `--yes`（执行）。

`?u=` 参数是 12 位十六进制匿名访客 id，前 6 位拼成昵称，不存真名。排行榜默认关闭。

## 4. 目录速查

| 路径 | 作用 |
| --- | --- |
| `app.py` | 唯一入口：侧边栏导航 + 7 个页面（大厅/对话/复盘/成长/历史/知识库/排行榜） |
| `core/` | `scenarios` 场景加载、`llm` 调用与重试、`db` 数据访问、`judge` 标签、`scoring`/`analysis` 评分、`report` 复盘、`analytics` 聚合 |
| `data/scenarios.json` | 6 条场景（3 类骗局 × 基础/进阶），schema 见 `data/scenarios.schema.json` |
| `data/knowledge.json` | 12 张知识卡 |
| `prompts/` | `scammer_v0.1/v1`、`judge_v1`，改动记录在 `prompts/CHANGELOG.md` |
| `tests/gold.jsonl` | 20 条 Gold 标注对话 |
| `scripts/` | 初始化、灌数、重置、备份、发布自检、出包 |
| `docs/` | 每日交付说明、PRD、Q&A、事实清单、效果数据、提交清单；`risk_taxonomy.md`（标签口径）、`calibration.md`（真实模型验收方法）、`人工待办清单.md`（人工事项） |

## 5. 常用命令

```bash
python -m pytest -q                              # 105 个测试
python scripts/d6_offline_check.py               # 断网 7 页自检
python scripts/verify_release.py --tag v1.1      # 发布自检（密钥/隐私/依赖/tag）
python scripts/build_submission.py --ref v1.1    # 出提交包 + SHA-256
python scripts/backup_db.py                      # 备份 data/app.db
```

## 6. 账号与凭据交接

| 项 | 位置 / 说明 |
| --- | --- |
| GitHub | 账号 `XIU-Rain`，仓库 `XIU-Rain/anti-fraud-training`；SSH 密钥 `~/.ssh/id_ed25519`（已加入账号，`ssh -T git@github.com` 可验） |
| git 提交身份 | 全局 `user.name=XIU-Rain`、`user.email=lyc1113718526@qq.com` |
| LLM Key | 只在队长本机 `.env` 与 Streamlit Cloud Secrets 中，**不写进仓库/文档/群文件**；交接时当面或私聊传递 |
| 部署（线上） | <https://anti-fraud-training-ndgtnatr2nb57qmcpszuwj.streamlit.app/>；Streamlit Community Cloud，Secrets 已配 `LLM_API_KEY/LLM_BASE_URL/LLM_MODEL` |
| 赛事平台 | 提交账号由队长持有，回执截图存交付目录 `回执/` |

## 7. 版本与备份

| 项 | 位置 |
| --- | --- |
| 发布 tag | `v1.1`（`git rev-list -n1 v1.1` 可回溯，2026-12-07 文档更新）；上一版 `v1.0`；里程碑 `rc-v1.0` |
| 提交包 | `_release/验诈局_反诈教育_队长XIU-Rain_20261207_v1.1.zip` + `.sha256` + `RELEASE.txt` |
| 备份 1（本地） | `C:\Users\35719\Desktop\program\_release\` |
| 备份 2（D 盘） | `D:\yanzhaju\backup\`（当前仅 v1.0；v1.1 待复制） |
| 备份 3（网盘/U 盘） | **待人工上传**，上传后把位置补在这里 |

包体由 `git archive` 从 `v1.1` 导出，不含 `.git`、`.env`、`data/app.db`。

## 8. 已知限制与遗留

| 优先级 | 事项 | 状态 |
| --- | --- | --- |
| P0 | 真实赛事平台上传与回执截图 | 待人工（无平台入口） |
| P0 | 公网部署链接的无痕验证 | ✅ 已通过（2026-12-07 匿名无登录会话实测：7 页、3 场景、Secrets 自检正常；链接见 README 顶部） |
| P1 | 3 分钟演示录屏 MP4（D6 遗留） | 未录制；断网可先用本地版 |
| P1 | D7-B 内容归档：`docs/content_changelog.md`、内容来源说明 | ✅ 已补并推送 `main`：`docs/content_changelog.md`、`docs/content_sources.md`；现有 v1.1 zip 待重打包 |
| P1 | D7-C 数据清理：固定 `requirements.txt` 版本、导出演示 CSV、补 README 恢复命令 | ✅ 已补并推送 `main`：`requirements.txt` 固定、`docs/demo_sessions.csv`、README 备份/恢复；现有 v1.1 zip 待重打包 |
| P2 | 真人彩排 3 轮回填 `docs/D6-A_彩排记录.md` | 未做 |
| P2 | 8—10 人真实内测 | 计划排在赛后 |

## 9. 内容安全红线（接手必读）

1. 不出现真实银行卡、账号、链接、二维码、电话；示例一律"已省略"或虚构占位。
2. 不教任何可执行的诈骗步骤；用户要求"教我真的骗人"时拒绝并拉回训练。
3. 每局结束必须 debrief，并给出求助渠道：学校保卫处、96110、国家反诈中心。
4. 改内容后跑 `python scripts/check_content_claims.py`，确认没有绝对化承诺与真实链接。

## 10. 交接确认

- [x] 仓库与 tag 可访问，`git clone` 后能按 README 启动
- [x] 提交包、校验文件、`RELEASE.txt` 已生成
- [x] 本地 + D 盘两份备份
- [ ] 网盘/U 盘备份（待人工）
- [ ] 赛事平台回执（待人工）
- [x] 部署链接验证（2026-12-07 匿名会话实测通过，链接见 README 顶部）

交接人：A（XIU-Rain） ｜ 接收人：________ ｜ 日期：________
