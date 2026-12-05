# D6-C 断网检查记录

> 目的：证明「断网也能演示」——本地 `streamlit run app.py` 能开、录屏能放、DB 能重置回演示数据。
> 检查时间：2026-12-05 12:19 / 12:26（Asia/Shanghai）　执行：`python scripts/d6_offline_check.py`
> 执行环境：真实仓库 `feat/c-data`（已并入 develop，HEAD 56076d0），venv Python 3.11.4

## 一、检查方法

| 项 | 做法 |
| --- | --- |
| 页面能否打开 | `streamlit.testing.v1.AppTest.from_file("app.py")` 进程内执行脚本，逐页切换功能导航，断言无异常且标题切换到位（防止「所有页都渲染成同一页」的假通过） |
| 数据页能否算 | 断网下直连 `data/app.db`，跑 `analytics.get_user_summary / get_progress / get_leaderboard / export_sessions_csv`，核对与最终数字表一致 |
| 聊天失败是否友好 | 把 `LLM_BASE_URL` 指到不可解析域名 `http://offline.invalid/v1`，调用 `core.llm.chat()`，断言抛 `LLMError` 且页面有可读提示 |
| 服务是否起得来 | `streamlit run app.py --server.port 8601 --server.headless true`（LLM 仍指向不可解析域名），请求 `/_stcore/health` 与 `/` |

## 二、检查结果

```
== 页面检查（AppTest，无浏览器/无外网）==
[OK] 训练大厅   元素块=15  指标卡=0 表格=0 警告=0
[OK] 情景对话   元素块=6   指标卡=0 表格=0 警告=0
[OK] 复盘报告   元素块=6   指标卡=0 表格=0 警告=0
[OK] 成长报告   元素块=6   指标卡=0 表格=0 警告=0
[OK] 历史记录   元素块=6   指标卡=0 表格=0 警告=0
[OK] 知识库    元素块=41  指标卡=0 表格=0 警告=0
[OK] 排行榜    元素块=6   指标卡=0 表格=0 警告=0

== 数据页计算（断网，直连 SQLite）==
[OK] 用户 1：4 局、平均分 67.8、最高 86.0、总时长 22.0 分钟、趋势点 4、排行榜 5 行、导出 4 行

== 聊天失败提示 ==
[OK] 断网调用耗时 2.4s：调用 LLM 失败（已重试 2 次，单次超时 30s）：APIConnectionError: Connection error.

结论：断网可用，全部通过
```

本地服务起得来（外网断开、LLM 不可达）：

| 请求 | 结果 |
| --- | --- |
| `GET http://127.0.0.1:8601/_stcore/health` | `200`，响应体 `ok` |
| `GET http://127.0.0.1:8601/` | `200`，7863 字节，`<title>Streamlit</title>` |

聊天失败时的页面行为：`send_turn` 捕获 `LLMError` → `retry_pending` 按钮 + 提示「对方暂时没有回应，你的消息已经保存，可以直接重试。」（`RETRY_HINT`），用户消息不丢，不白屏。

## 三、DB 重置到演示数据

```bash
python scripts/reset_demo.py --yes --rebuild   # 清空并重建库
python scripts/seed_demo.py --reset            # 5 用户 × 4 轮 = 20 局演示数据
python scripts/d6_effect_report.py             # 重算图表与最终数字表
```

- 连跑两遍 `reset + seed`，`docs/D6-C_最终数字表.md` 的 md5 均为 `e909428d00e86de5dc5d50dee5010d7d`，stdout 完全一致 → **可复现**。
- 演示数据来源一行写在两张图右下角：「数据来源：data/app.db（演示数据）」，避免把演示数字当真实内测数字。

## 四、录屏 / 现场演示清单

1. `streamlit run app.py`（不联网）→ 打开首页「训练大厅」；
2. 切「成长报告 / 排行榜 / 历史记录」看演示数据图表（不需网络）；
3. 断网状态下进「情景对话」发一条消息 → 3 秒内出现「对方暂时没有回应…可以直接重试」，点「重试」仍失败但提示不消失、不白屏；
4. 演示结束用上面三条命令把库重置回演示数据。

## 五、已知边界

- 断网时**不能**真跑完一局带 LLM 的对话（设计如此，提示可重试）；录屏建议用已生成的复盘报告页做讲解。
- AppTest 用默认游客身份，因此「成长报告」指标卡为 0（演示数据属于「演示用户」）；数据页能否算数由上面「数据页计算」一项直接验证。
