# D3-B 修复与交付说明

日期：2026-12-02

## 本次修复

1. 按真实内容归位 D3 文件，不使用上传时的错位文件名。
2. 保留 D2 已修复的 `core/llm.py`，不回退 400 重试、text response_format、system history 和 PowerShell 提示修复。
3. 保留并升级完整骗子 Prompt，统一 `scam_type`、`basic/advanced`、10/12 轮，不采用技术占位说明。
4. 六条 D2 对话线已转换为 `data/scenarios.json`；阶段增加 `stage_name/text`，31 条 red_flag 证据均可追溯。
5. Judge 改为严格原文证据校验，批量保留 role，拒绝重复 message_id，并补齐非 `sk-` Key 脱敏。
6. 补齐 20 条 gold、两个数据校验脚本、Judge 测试脚本及无网络回归测试。
7. 保留原完整 `.gitignore`，仅追加本地测试记录等规则。

## 已执行的离线验证

| 检查 | 结果 |
|---|---|
| `tests/validate_gold.py` | 20 条通过；10 safe / 5 danger / 5 boundary |
| `tests/validate_scenarios.py` | Draft 2020-12 校验通过；6 场景、31 条证据 |
| `python scripts/test_judge_real.py --dry-run` | 20 条 gold 与 Judge Prompt 装配通过；0 次 API 调用 |
| `python -m pytest -q` | 105 passed（2026-12-07 复核；D3 当日记录为 22 个测试） |

这些结果只证明离线结构、契约和代码逻辑检查通过，不代表真实模型输出质量已经验收。标签口径与已知评分差异见 `docs/risk_taxonomy.md`；真实模型一致率、稳定性和延迟的验收方法见 `docs/calibration.md`。

## 真实模型测试状态

当前本机未配置 `LLM_API_KEY`、`LLM_BASE_URL`、`LLM_MODEL`，因此：

- 六线真实连通/P95：未执行；
- 20 条 gold 真实模型一致性：未执行；
- 不得写成“6/6 成功”或“一致率 ≥80%”。

配置本机 `.env` 后，执行：

```powershell
.\.venv\Scripts\python.exe scripts\test_llm.py
.\.venv\Scripts\python.exe scripts\test_judge_real.py
```

Judge 的通过条件为完整 20 条、调用失败 0、标签集合完全一致率至少 80%。三次重复、同对话评分波动、首轮 P95 的记录模板见 `docs/calibration.md`；未按该模板留记录，不得写“真实模型已通过”。

## 整合提醒

B 线只提交 `feat/b-content`，不直接修改 `main`。`feat/c-data` 的旧场景加载器仍使用顶层数组、`name/description` 和 `easy/medium/hard`；负责人整合时需先适配 D3 容器与字段，不能直接混读。
