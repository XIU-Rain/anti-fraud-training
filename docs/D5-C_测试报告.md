# D5-C 边界测试、备份与性能 · 测试报告

- 日期：2026-12-04
- 分支：`feat/c-data`（基于 3a78120，已包含 develop 最新 860ace4）
- 环境：Windows 11 / Python 3.11.4 / Streamlit（本地 venv） / SQLite（WAL）
- 复现命令：见文末「附录 A」

## 一、验收对照

| 验收项 | 要求 | 实测 | 结论 |
| --- | --- | --- | --- |
| 无 P0 | P0 清零 | 4 个 P0 全部修复，105 条自动化用例全绿 | ✅ |
| 备份可恢复 | 备份能还原 | 删除 40 条消息后从备份恢复，40 条全部找回 | ✅ |
| 查询 <100ms | 最近训练/报告/排行榜 | 1000 局数据下 P95 最高 11.53ms | ✅ |
| 清单有负责人 | P0/P1 有 owner | 见 `docs/D5-C_P0P1清单.md` | ✅ |

## 二、测试范围与结果

自动化：`pytest` 全量 **105 passed**（原有 94 条 + 新增 11 条边界用例），耗时约 16s。

| # | 场景 | 用例 | 做法 | 结果 |
| --- | --- | --- | --- | --- |
| 1 | 全新库启动（白屏 P0 回归） | `test_fresh_init_db_does_not_crash_and_builds_indexes` | 空目录 `init_db(rebuild=True)`，检查表与索引 | ✅ 通过 |
| 2 | 空输入 | `test_empty_conversation_raises_readable_error` | 空列表 / 纯空白消息 | ✅ 抛「没有可分析的消息」 |
| 3 | 分析失败有提示（P0 回归） | `test_analysis_failure_keeps_real_reason` | 失败原因落库，`get_analysis` 能读到真实原因 | ✅ 通过 |
| 4 | 失败后重试 | `test_retry_after_failure_overwrites_to_completed` | pending→failed→completed 覆盖 | ✅ 通过 |
| 5 | 超长输入 5000 字 | `test_5000_char_message_roundtrip` | 5000 字中文入库/读出完全一致 | ✅ 通过 |
| 6 | 重复点击/重复内容 | `test_duplicate_content_messages_have_distinct_ids` | 同内容两次写入，主键独立 | ✅ 通过 |
| 7 | 数据库锁定参数 | `test_wal_and_busy_timeout_enabled` | `journal_mode=wal`、`busy_timeout=5000` | ✅ 通过 |
| 8 | 写锁等待 | `test_write_waits_for_lock_then_succeeds` | 另一连接 `BEGIN IMMEDIATE` 占锁 0.3s，写入排队后成功 | ✅ 无 database is locked |
| 9 | 并发写 | `test_concurrent_writes_do_not_raise_locked` | 4 线程 × 25 条并发写入 | ✅ 100 条全部落库 |
| 10 | 备份→恢复 | `test_backup_then_restore_roundtrip` | 备份、删数据、恢复、校验行数 | ✅ 5→0→5 |
| 11 | 备份命名 | `test_backup_uses_single_file_naming` | `backup/app_YYYYMMDD.db` | ✅ 通过 |

### 手工/半自动验证（UI 层）

UI 层用例受 Streamlit 运行时限制无法 headless 断言，按下列步骤人工点检（改动位置已标注）：

1. 空输入：聊天页直接回车/发送纯空格 → 顶部黄条「请输入内容后再发送」，不产生消息、不调 LLM（`app.py` `send_turn`）。
2. 超长输入：粘贴 6000 字发送 → 提示「单条消息最多 5000 字，已截断后发送」，入库为 5000 字（`MAX_INPUT_CHARS`）。
3. 重复消息：LLM 超时出现「重试获取回复」后连点两次 → 第二次提示「对方已经回复了，请直接继续对话」，不会多出一条助手消息（`retry_pending` 无 pending 直接返回）。
4. 结束语重复：骗子主动结束（llm_end）时不再额外补一条「本局训练已结束」，会话尾部没有两条相同收尾（`finish_session`）。
5. 分析失败无提示：复盘页失败态可展开「失败原因（排查用）」，显示真实异常（如 `复盘生成失败：没有可分析的消息…`）；点「重试复盘」失败时 `st.error` 直接展示原因。

## 三、P0 修复明细

| 编号 | 问题 | 根因 | 修复 | 验证 |
| --- | --- | --- | --- | --- |
| P0-1 | 新库白屏 | `core/db.py` `init_db()` 里残留旧 analyses 建表语句，列名拼错为 `ssession_id` / `afety_score`，导致 `CREATE INDEX idx_analyses_session` 报 `no such column: session_id`，整个 `executescript` 中断，表/索引都没建出来 | 删除 init_db 内的旧 DDL，analyses 统一由 `ensure_analysis_table()` 建；索引只保留 `idx_sessions_user` / `idx_messages_session` | 用例 1 通过；真实仓库 `data/app.db` 修复前只有 4KB、0 张表（现场证据），修复后建出 users/sessions/messages/analyses + 三个索引，`integrity_check=ok` |
| P0-2 | 空/超长输入打崩或超时 | `chat_input` 无任何校验，空白串会入库，5000+ 字直接送 LLM | `send_turn` 先 `strip`，空则提示并 `st.rerun()`；超过 `MAX_INPUT_CHARS=5000` 截断并提示 | 用例 2、5 通过 |
| P0-3 | 重复消息 | ① 重试按钮可重复触发，pending 已被上一轮清掉时会把「上一条助手回复」当用户输入再发一次；② `finish_session(reason="llm_end")` 在骗子回复已落库后又补一条结束语 | ① `retry_pending` 无 pending 直接返回并提示；② `finish_session` 仅 `user_end`/`max_turns` 追加结束语；③ 用户继续发言时清掉 `pending_turn` | 用例 6 通过；UI 点检 3、4 |
| P0-4 | 分析失败无提示 | `run_session_analysis` 把任何异常都写成「复盘生成失败，请稍后重试」，真实原因只进日志 | 落库改为 `复盘生成失败：{_short_error(exc)}`（500 字截断、密钥已脱敏）；复盘页失败态与重试按钮均展示原因 | 用例 3 通过；UI 点检 5 |

## 四、P1 清单（记录不修）

| 编号 | 问题 | 影响 | 建议 | 负责人 |
| --- | --- | --- | --- | --- |
| P1-1 | LLM 调用无自动重试/退避，只有手动「重试获取回复」 | 网络抖动时用户要多点一次 | 加 2 次指数退避重试 | 待定 |
| P1-2 | 每次请求把全部历史消息送给 LLM，无窗口截断 | 长对话 token 成本线性上涨，可能触发上下文超限 | 只保留最近 N 轮 + 摘要 | 待定 |
| P1-3 | 备份依赖手动执行，无定时任务 | 忘记备份就没有当日快照 | 用 Windows 任务计划/ cron 每日跑 `scripts/backup_db.py` | 待定 |
| P1-4 | 复盘是同步阻塞，结束一局要等 10—30s | 用户以为页面卡死 | 改成后台任务 + 轮询状态 | 待定 |
| P1-5 | 无登录鉴权，`current_user_id` 默认游客，所有人能选所有复盘 | 内测数据互相可见 | 加登录或至少按设备隔离 | 待定 |
| P1-6 | 日志只有控制台输出，无落盘/轮转 | 线上问题难追溯 | 加 RotatingFileHandler | 待定 |
| P1-7 | `scripts/seed_demo.py` 之前不结束会话、不写 sessions.score，内测表全是 0 | 指标失真（已顺手修复） | 已修，纳入本次变更 | 已修 |

## 五、性能：查询耗时

数据集：200 用户 × 5 局 = **1000 局、6000 条消息、1000 条复盘**，每组查询跑 20 次取分位数（`scripts/d5_bench.py`）。

| 查询（页面实际调用） | P50 | P95 | MAX | 结论 |
| --- | --- | --- | --- | --- |
| 最近训练 `list_sessions` | 7.25ms | 9.13ms | 9.50ms | ✅ |
| 报告 `get_session` | 7.33ms | 10.12ms | 10.27ms | ✅ |
| 报告 `get_analysis` | 8.47ms | 9.65ms | 11.37ms | ✅ |
| 排行榜 `get_leaderboard` | 10.42ms | 11.24ms | 17.20ms | ✅ |
| 成长 `get_user_summary` | 9.15ms | 10.62ms | 11.85ms | ✅ |
| 成长 `get_latest_dims` | 8.34ms | 10.14ms | 10.64ms | ✅ |
| 成长 `get_weakest_scenario` | 9.27ms | 10.93ms | 11.00ms | ✅ |
| 成长 `get_progress` | 10.37ms | 11.53ms | 11.82ms | ✅ |

阈值 P95 < 100ms，全部达标（最慢 11.53ms，余量约 8.7 倍）。

### 索引

| 索引 | 表(列) | 用途 | 状态 |
| --- | --- | --- | --- |
| `idx_sessions_user` | `sessions(user_id)` | 我的训练/成长报告 | ✅ 已建 |
| `idx_messages_session` | `messages(session_id)` | 报告取整局对话 | ✅ 已建 |
| `idx_analyses_session` | `analyses(session_id)` | 复盘读取（唯一索引） | ✅ 已建 |

## 六、备份与恢复

产物：

- 真实仓库 `backup/app_20261204.db`：初始化后的真实库快照（36.0 KB，users/sessions/messages/analyses 均为 0 行，`integrity_check=ok`）。真实库修复前是 4KB 空文件（0 张表），已按 P0-1 修复后初始化。
- 恢复演练在克隆库上进行（`backup/app_20261204.db`，users=3 / sessions=20 / messages=40 / analyses=20）：手动删除 40 条 messages → `--restore` → 40 条全部找回。

- 备份方式：`sqlite3.Connection.backup()` 一致性快照（不是直接 copy，WAL 里的数据也会落盘），先写 `.tmp` 再原子替换，成功后切到 DELETE 日志模式，保证备份是**单个自包含文件**。
- 恢复机制：恢复前自动生成 `backup/pre_restore_*.db` 兜底，先清掉旧 `-wal`/`-shm` 再覆盖，最后做 `integrity_check`。

日常命令：

```bash
# 备份（当天重复执行会覆盖当天文件）
python scripts/backup_db.py

# 查看所有备份及完整性
python scripts/backup_db.py --list

# 从备份恢复（会先自动备份当前库）
python scripts/backup_db.py --restore backup/app_20261204.db
```

手工恢复（不依赖脚本）：

```bash
cp data/app.db data/app.db.bak
cp backup/app_20261204.db data/app.db
rm -f data/app.db-wal data/app.db-shm
```

> 注意：恢复前先停掉正在运行的 Streamlit，否则进程内的连接会继续写旧库。

## 七、内测数据表

脚本：`python scripts/export_metrics.py --out docs/内测数据表.md`（同时输出 `reports/内测数据表_YYYYMMDD.csv`）。

演示数据（`scripts/seed_demo.py`，20 局）导出结果：

| 指标 | 值 |
| --- | --- |
| 总对局 | 20 |
| 完成局 | 20 |
| 完成率 | 100.0% |
| 平均用时（分钟） | 7.5 |
| 平均分 | 64.2 |
| 复盘已完成 | 20 |
| 复盘成功率 | 100.0% |

完整分用户表见 `docs/内测数据表.md`。

## 八、改动文件

| 文件 | 类型 | 说明 |
| --- | --- | --- |
| `core/db.py` | 修 P0 | 删除 init_db 内列名拼错的 analyses DDL，索引恢复 |
| `app.py` | 修 P0 | 输入空/超长校验、重试防重复、结束语去重、失败原因落库并展示 |
| `scripts/backup_db.py` | 新增 | 备份/恢复/列表，一致性快照 + 完整性校验 |
| `scripts/d5_bench.py` | 新增 | 查询耗时基准（默认 1000 局） |
| `scripts/export_metrics.py` | 新增 | 内测数据表导出（完成率/平均用时/平均分） |
| `scripts/seed_demo.py` | 改进 | 演示数据补 end_session/score/用时，指标可用 |
| `tests/test_d5_robustness.py` | 新增 | 11 条边界与恢复用例 |
| `docs/内测数据表.md`、`reports/内测数据表_20261204.csv` | 产物 | 内测数据表 |
| `backup/app_20261204.db` | 产物 | 当日备份（`*.db` 被 gitignore，标签/压缩包交付） |

## 附录 A：复现命令

```bash
cd anti-fraud-training
PYTHONIOENCODING=utf-8 .venv/Scripts/python -m pytest -q          # 105 passed
PYTHONIOENCODING=utf-8 .venv/Scripts/python scripts/d5_bench.py   # 查询基准
PYTHONIOENCODING=utf-8 .venv/Scripts/python scripts/backup_db.py  # 备份
PYTHONIOENCODING=utf-8 .venv/Scripts/python scripts/export_metrics.py --out docs/内测数据表.md
```

## 附录 B：未覆盖/风险提示

- 真实 LLM 的超时与限流未打真实网络（用例用异常注入方式验证落库与提示），上线前建议用真实 key 跑一次「断网→重试」链路。
- 并发压测止于 4 线程 × 25 条（内测规模够用）；若推广到 50+ 人同时在线，建议再跑一次 8 线程压测。
- Streamlit 单进程部署下 `session_state` 按浏览器会话隔离，但无鉴权，内测阶段请勿把公网地址发给外部人员。
