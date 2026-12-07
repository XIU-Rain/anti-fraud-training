# D4-B 修复与交付说明

日期：2026-12-03
状态：**本地整理与离线验证完成；2026-12-03 经用户授权，按本地已测试版逐字上传至既有 `feat/b-content`**。不动 `main`，不新建分支，不擅自开 PR/合并。

## 一、附件真实映射（12 个 URL 附件再次严重串名）

| 上传文件名 | 真实内容 | 处理 |
|---|---|---|
| `download` | `.env.example` | 与本地版一致，保留本地 |
| `README.md` | 精简 `.gitignore`（含 mock/real 记录规则） | 新规则合并进本地完整 `.gitignore` |
| `requirements.txt` | `docs/llm.md`（D4 版） | 作为底稿，修正后重写 |
| `analyze.py` | `requirements.txt`（缺 jsonschema） | **拒绝**：保留本地含 jsonschema 版 |
| `llm.py` | `core/analyze.py`（D4 参考实现） | 采纳并修复封顶误判（见下） |
| `__init__.py` | `core/judge.py`（旧 D3 底 + 新兜底） | 只采纳兜底能力，**拒绝全部回退** |
| `scenarios.json` | `core/llm.py`（旧 D2，多处回退） | **拒绝**：保留 D2 修复版 |
| `scenarios.schema.json` | `core/__init__.py` | 与本地一致 |
| `download (2)` | `data/scenarios.json`（空容器） | **拒绝**：保留六场景数据 |
| `download (3)` | `data/scenarios.schema.json`（旧 schema，无 stage_name/text） | **拒绝**：保留 D3 schema |
| `gold.jsonl` | `prompts/judge_v1.md` | 与本地完整版核对，保留本地 |
| `validate_gold.py` | `prompts/scammer_v1.md`（旧技术占位） | **拒绝**：保留完整骗子 Prompt |

本地附件：`验诈局_D4B_文案素材_v1.0.docx`（内容交付，已复制到 docs/ 并转写 md）；`data/scenarios_d4_supplement.json`（内容草案，规范化后入库为待确认提案）。

## 二、拒绝的回退项（附件 judge/llm 相对 D3 修复版）

- Judge：60% 二元组相似度证据放行、跨消息拼接、批量丢 role、重复 message_id 静默覆盖、空标签约束缺失、suggestion 无 40 字限制、仅 `sk-` 脱敏。
- LLM：非 JSON 模式传 `response_format={"type":"text"}`、history 允许 system、400 盲目重试、bash export 提示。
- 数据：空场景容器、旧 schema（会拒绝现有 stage_name/text）、占位 Prompt（{{difficulty}} 数字、{{goal}}、{{risk_tags}}、默认 8 轮）。
- 依赖：requirements 缺 `jsonschema`。

## 三、D4 新增与修复

1. `core/analyze.py`：采纳 B 线参考实现，并修复三处口径问题：
   - 接受判定支持"把"字句（原正则漏掉"我这就**把**验证码发给你"，封顶不会触发）；
   - 同一句含拒绝/核实措辞不判接受（"我马上给辅导员打电话核实"不再误封顶）；接受须指向危险对象或动作（"好的，我发你课表"不封顶）；
   - 风险机会只来自 assistant 消息，用户消息标签不构成扣分机会。
2. `core/judge.py`：在 D3 修复版上合并 `rule_fallback()` 与 `judge_conversation(..., fallback=False)`；兜底证据改为原文单个连续片段（原实现用"、"拼接多段，破坏逐字可追溯）；第一人称拒绝/举报不贴标签；默认严格模式不变。
3. `scripts/test_judge_real.py`：由 `scripts/test_judge.py` 更名，记录改 `docs/test_record.real.json`；上传时需同步删除远端旧 `scripts/test_judge.py`。
4. `scripts/test_judge_mock.py`：新增 Mock 层 18 例（解析/严格/兜底/缺条/重复 id/评分/封顶/状态），不联网。
5. `data/scenarios_d4_supplement.json`：草案规范化（severity 高/中→high/medium；scam_type 对齐枚举），保持 `pending_team_confirmation`，不并入公共数据；新增 `tests/validate_d4_supplement.py`。
6. `tests/test_analyze_unit.py`（13 例）、`tests/test_judge_unit.py` 追加兜底回归（6 例）。
7. `.gitignore` 追加 mock/real 记录与 `.mock_tmp/`；`docs/llm.md` 重写为 D4 版（返回结构以代码为准、脚本名以实际文件为准、分支规则按 D4 约定）。
8. `docs/D4-B_内容交付.md`：docx 的仓库可读版，修正样例中 label 字符串/severity 中文等契约错误。

## 四、离线验证结果（全部通过）

| 检查 | 结果 |
|---|---|
| `tests/validate_gold.py` | OK gold=20（10 safe / 5 danger / 5 boundary） |
| `tests/validate_scenarios.py` | OK 6 场景、31 条证据可追溯 |
| `tests/validate_d4_supplement.py` | OK 草案 6 场景、34 条结构化证据；11/34 可定位到当前场景原文，其余引用 D2 线（信息项，待确认） |
| `scripts/test_llm.py --dry-run` | 6 场景 Prompt 渲染通过，api_calls=0 |
| `scripts/test_judge_real.py --dry-run` | OK gold=20 few_shot=3 api_calls=0 |
| `scripts/test_judge_mock.py` | 18/18 通过，network_calls=0 |
| `pytest tests -q` | **41 passed** |
| `compileall` | 通过 |

> 2026-12-07 复核：当前包内 `scripts/test_llm.py` 不支持 `--dry-run`（运行会真实调用），`scripts/test_judge_mock.py` 已不在包内；上表相关行是 D4 当日记录，不能按当前包复跑。当前离线校验以 `python -m pytest -q`（105 passed）和 `python scripts/test_judge_real.py --dry-run` 为准。

## 五、未完成 / 待确认（如实记录）

- 真实模型测试未执行（六线连通/P95、20 条 gold 一致率）；沿用"不管 Key"决定，不伪造结果。
- `red_flags_structured`、`source_status` 等公共契约变更待群内三方确认；确认前不改公共 schema/scenarios。
- 草案证据落点与 B 线当前 stage.text 不完全一致（11/34），并入前需统一。
- C 侧旧加载器与 D3 容器不兼容，整合时由负责人适配；本次不改 `feat/c-data`。
- D3 遗留 7 项联合验收均未通过测试，不写成已通过。
- A 线也有 `judge_conversation`/`analyze_conversation` 实现，集成时以哪份为准需三方确认；B 线不覆盖 A 线。

## 六、上传范围（2026-12-03 执行）

本次按**本地已测试包整体逐字同步**到 `feat/b-content`（含 D3 基线文件，一并消除 D3 前三次提交远端压缩/改写版与本地已测试版的差异）。D4 新增/修改的关键文件：`core/analyze.py`、`core/judge.py`、`prompts/judge_v1.md`（补 fallback 签名与 rule_fallback 说明）、`scripts/test_judge_mock.py`、`scripts/test_judge_real.py`、`tests/test_analyze_unit.py`、`tests/test_judge_unit.py`、`tests/validate_d4_supplement.py`、`data/scenarios_d4_supplement.json`、`.gitignore`、`docs/llm.md`、`docs/D4-B_内容交付.md`、`docs/D4-B_交付说明.md`；同步基线：`core/llm.py`、`core/__init__.py`、`requirements.txt`、`.env.example`、`data/scenarios.json`、`data/scenarios.schema.json`、`tests/gold.jsonl`、`tests/validate_gold.py`、`tests/validate_scenarios.py`、`tests/test_llm_contract.py`、`scripts/test_llm.py`、`prompts/scammer_v1.md`、`docs/D2-B_内容交付.md`、`docs/D3-B_交付说明.md`；并删除远端 `scripts/test_judge.py`（已更名为 test_judge_real.py）。

不上传：`.env`、三类测试记录 json、docx 二进制（GitHub 文本推送不支持，保留本地；仓库以 md 版为准）。
