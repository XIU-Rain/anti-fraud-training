# 真实模型校准与验收方法（Calibration）

> 版本：v1.0 ｜ 日期：2026-12-07 ｜ 状态：**方法已就绪，真实模型尚未执行**
> 适用：D2 六线对话、D3 标签一致率/评分稳定性、D5 真实模型回归。
> 铁律：没有真实 Key、没有完整 20 条记录，就写“未执行”；不能把 Mock、dry-run、离线规则通过写成“真实模型达标”。

## 1. 当前状态

| 项目 | 状态 | 证据/说明 |
| --- | --- | --- |
| 本机 `.env` 三个变量 | 未配置 | 文档与仓库均无 Key；线上 Streamlit Secrets 有 Key，但不能用于本机记录 |
| 六线真实连通 | 未执行 | `scripts/test_llm.py` 只做单次连通；六条场景见 `data/scenarios.json` |
| 20 条 Gold 真实一致率 | 未执行 | `docs/test_record.real.json` 不存在；dry-run 只校验结构 |
| 同对话 3 次评分波动 | 未执行 | 需真实模型 + 同一组学员话术 |
| 首轮回复 P95 | 未执行 | 无专用 P95 脚本；用 `test_llm.py` 连续采样只能作单轮代理指标 |
| 危险操作 cap | 代码已实现 | 逐条 `core/scoring.py`；整场 `core/analysis.py`；真实模型未验收 |

> 截至 2026-12-07，以上“未执行”项就是 D3-B/D5-B 不能写成“通过”的原因。

## 2. 测试对象与通过线

### 2.1 Gold 集

- 文件：`tests/gold.jsonl`，20 条。
- 构成：`safe_01–10`（安全/提醒）、`danger_01–05`（明确风险）、`boundary_01–05`（边界/提及风险词但属提醒）。
- 判定：模型输出的 `label` 集合与 `expected_labels` **完全相等**（不是子集、不是“包含即可”）。
- 通过线（计划书 D3）：完整 20 条、调用失败 0、完全一致率 ≥ 80%。

### 2.2 评分稳定性

- 同一场景、同一组预写学员话术、同一模型/提示词，连续跑 3 局。
- 记录每局总分与四维分；通过线：3 局总分最大值 − 最小值 ≤ 5 分。
- 若某局触发危险 cap，单独记录 `score_capped=true`，不把封顶后的 40 分当作“稳定”。

### 2.3 首轮延迟

- 计划书 D2 指标：P95 < 8 秒。
- 口径：学员发出第一条消息到收到完整首轮回复的墙钟时间；不是数据库查询 P95。
- 注意：`scripts/d5_bench.py` 测的是 DB 查询 P95（<100ms），与 LLM 延迟无关，不能混用。

## 3. 执行步骤

### 3.1 准备（只做一次）

```powershell
Copy-Item .env.example .env
notepad .env
# 填入 LLM_API_KEY / LLM_BASE_URL / LLM_MODEL；不要提交 .env
python -m pip install -r requirements.txt
```

确认没有把 Key 写进命令历史、截图或文档。

### 3.2 连通与结构预检

```powershell
python scripts/test_llm.py
python scripts/test_judge_real.py --dry-run
```

- `test_llm.py` 成功会打印 `model`、`elapsed`、`reply`；失败按真实错误退出，不伪造。
- `test_judge_real.py --dry-run` 只校验 20 条 Gold、Prompt 占位符和 few-shot，**0 次 API 调用**；输出 `OK gold=20 ... api_calls=0`。

### 3.3 跑 20 条 Gold（3 次）

```powershell
python scripts/test_judge_real.py
Copy-Item docs/test_record.real.json docs/test_record.real.run1.json

python scripts/test_judge_real.py
Copy-Item docs/test_record.real.json docs/test_record.real.run2.json

python scripts/test_judge_real.py
Copy-Item docs/test_record.real.json docs/test_record.real.run3.json
```

每次脚本会打印：

```text
summary total=20 matched=... failed_calls=... accuracy=... passed=True/False
```

`docs/test_record.real.json` 默认被 `.gitignore` 忽略；三次副本仅用于本次校准归档，不要塞进提交包。

### 3.4 首轮延迟采样（代理指标）

在 PowerShell 中连续采 20 次单轮连通：

```powershell
$values = 1..20 | ForEach-Object {
    $line = python scripts/test_llm.py | Select-String '^elapsed='
    if ($line) { [double]($line.Line -replace 'elapsed=', '' -replace 's$', '') }
}
$sorted = $values | Sort-Object
"n={0} P50={1:N2}s P95={2:N2}s max={3:N2}s" -f `
  $sorted.Count, `
  $sorted[[math]::Floor($sorted.Count * 0.50)], `
  $sorted[[math]::Ceiling($sorted.Count * 0.95) - 1], `
  $sorted[-1]
```

说明：

- 这只是“单轮短回复”的延迟代理，不等于完整首轮对话 P95；正式验收应在 6 条场景各跑 1 次首轮，记录墙钟时间。
- 若 n<20，不计算 P95，只报实测 min/median/max。
- 公网冷启动、网络抖动、模型排队都要记录在备注里，不能只留一个好看的数字。

### 3.5 同对话 3 次评分

1. 选一个进阶场景（建议 `teacher_advanced_01`），准备 8–10 句固定学员话术，覆盖“质疑 → 核实 → 拒绝转账”。
2. 连续开 3 局，每局都使用同一组话术；不要中途改 Prompt/模型。
3. 每局结束记录：总分、风险识别、安全应对、响应效率、场景完成、是否 cap、风险等级。
4. 计算 3 局总分的 max−min；>5 分即不通过，需检查 Judge 随机性、Prompt 和历史截断。

### 3.6 危险操作 cap 抽查

用一局明确接受转账/验证码/屏幕共享的对话（可用 Gold 的 danger 样例改造），确认：

- 逐条评分：出现 `transfer`/`code`/`link`/`screen_share` 时 `capped=true`，`total ≤ 40`。
- 整场评分：`dangerous_acceptance=true` 时 `total ≤ 40`；仅出现 `link` 不触发整场 cap（见 `docs/risk_taxonomy.md` 的口径差异）。

## 4. 记录模板

把下面表格填进本文件“执行记录”，或另存 `docs/calibration_run_YYYYMMDD.md`：

```markdown
## 执行记录 YYYY-MM-DD

- 模型：`deepseek-chat` / 其他：
- 接口：`https://api.deepseek.com/v1`
- 执行人：
- 代码版本/tag：
- 网络环境：

| 轮次 | 时间 | total | matched | failed_calls | accuracy | passed |
| --- | --- | --- | --- | --- | --- | --- |
| run1 |  | 20 |  |  |  |  |
| run2 |  | 20 |  |  |  |  |
| run3 |  | 20 |  |  |  |  |

| 稳定性 | 第1局 | 第2局 | 第3局 | max-min | 判定 |
| --- | --- | --- | --- | --- | --- |
| 总分 |  |  |  |  | ≤5 |
| 风险识别 |  |  |  |  | 记录 |
| 安全应对 |  |  |  |  | 记录 |
| 响应效率 |  |  |  |  | 记录 |
| 场景完成 |  |  |  |  | 记录 |

| 延迟 | n | P50 | P95 | max | 判定 |
| --- | --- | --- | --- | --- | --- |
| 单轮代理 | 20 |  |  |  | P95<8s |
| 六场景首轮 | 6 |  |  |  | 记录 |

结论：通过 / 不通过（不通过必须写具体失败项，不得只写“基本通过”）。
```

## 5. 判定与回填

全部满足才算真实模型验收通过：

- [ ] 20/20 条跑完，`failed_calls=0`。
- [ ] 三次运行每次 `label_exact_set_accuracy ≥ 0.8`。
- [ ] 三次运行的一致率极差 ≤ 5 个百分点（记录，不作为硬线时可注明）。
- [ ] 同对话 3 局总分 max−min ≤ 5。
- [ ] 首轮 P95 < 8s（或明确记录未达标及原因）。
- [ ] 危险 cap 抽查通过。

回填位置：

- `docs/D3-B_交付说明.md` 的“真实模型测试状态”改为实测结果，并附 `test_record.real.run*.json` 的摘要。
- `docs/calibration.md` 本文件“执行记录”。
- `docs/regression.md`（D5 回归记录）与 `docs/HANDOVER.md` 的验收状态。
- 任何“未执行”都不能改成“通过”；没有记录的数字不能写进汇报。

## 6. 已知限制

- 20 条 Gold 很小，80% 只说明“这批样本过线”，不等于泛化准确率。
- 完全集合相等很严格；模型多标一个近义标签也会判错，这是有意的保守口径。
- 当前只有单模型、单标注人；没有双人标注一致性（Cohen's κ），不能声称“标注者间一致”。
- 没有专用 LLM P95 脚本；`test_llm.py` 的采样是代理指标，正式验收需按场景补测。
- `link` 在逐条与整场评分中的 cap 口径不同，已在 `docs/risk_taxonomy.md` 记录，统一前不要混算。

## 7. 相关文件

- `tests/gold.jsonl`、`tests/validate_gold.py`
- `prompts/judge_v1.md`、`core/judge.py`
- `scripts/test_llm.py`、`scripts/test_judge_real.py`
- `docs/risk_taxonomy.md`、`docs/D3-B_交付说明.md`
