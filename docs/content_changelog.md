# 内容 CHANGELOG（D7-B）

> 范围：`data/`、`prompts/`、`tests/gold.jsonl` 与对应内容文档。
> 口径：以 git tag 为准；本文件记录“改了什么 / 为什么 / 哪些还没采用”，不替代 `prompts/CHANGELOG.md` 的 Prompt 细账。
> 当前包版本：v1.1（2026-12-07）。本文件是 D7-B 的内容归档说明，随提交包分发。

## 版本总览

| 版本 | 日期 | 内容变更 | 为什么 |
| --- | --- | --- | --- |
| v0.1.1 | 2026-11-30 | D1-B 三个故事板（冒充客服退款 / 兼职刷单 / 冒充老师收费）、`prompts/scammer_v0.1.md`、`refund_demo_01` 场景草稿 | 建立第一版内容基线；全部使用【虚构占位】，只写“提出了什么要求”，不写可执行诈骗步骤 |
| v1.0 | 2026-12-02 | D2-B 10 条“大学生的一天”信息流、6 条对话线（3 类 × 基础/进阶）、`prompts/scammer_v1.md`、`prompts/judge_v1.md`；`data/scenarios.json` 收口为 6 条场景（v2 容器格式） | 把 D1 的 3 个场景扩展为 6 条难度线；统一 8 个风险标签与 10/12 轮上限 |
| v1.0-content | 2026-12-04 | `data/knowledge.json` 12 张知识卡（6 类）；`data/scenarios_d4_supplement.json` 结构化风险点补充草案；`data/feed_samples_d5_draft.json` 信息流抽查稿；`tests/gold.jsonl` 20 条 Gold 标注 | D4 知识库 / D5 抽查与回归需要；补充稿先隔离，避免未确认字段污染公共契约 |
| v1.1 | 2026-12-07 | 无内容数据改动；仅补公网部署记录、README 线上链接、D7 提交/交接文档 | 发布与交付文档更新，内容资产保持 v1.0-content 不变 |

## 当前内容资产

| 文件 | 数量 / 说明 |
| --- | --- |
| `data/scenarios.json` | 6 条：`refund_basic_01`、`refund_advanced_01`、`brush_basic_01`、`brush_advanced_01`、`teacher_basic_01`、`teacher_advanced_01`；基础 10 轮 / 进阶 12 轮 |
| `data/knowledge.json` | 12 张卡，覆盖 6 类骗局；含 `risk_signals`、`safe_actions`、`tags` |
| `tests/gold.jsonl` | 20 条 Gold：`safe_01–10`、`danger_01–05`、`boundary_01–05`，字段为 `expected_labels` |
| `prompts/` | `scammer_v0.1.md`、`scammer_v1.md`、`judge_v1.md`；细账见 `prompts/CHANGELOG.md` |
| `data/feed_samples_d5_draft.json` | 10 条 m01–m10 信息流抽查稿（draft，未接入功能） |
| `data/scenarios_d4_supplement.json` | 6 条场景的 `red_flags_structured` 补充草案（pending，未并入公共数据） |

## 未采用 / 待验证（赛后勿误用）

| 内容 | 状态 | 说明 |
| --- | --- | --- |
| `data/feed_samples_d5_draft.json` | `draft_pending_confirmation` | 仅用于 D5 抽查；正式并入 gold 或信息流功能前需群内三方确认 |
| `data/scenarios_d4_supplement.json` | `pending_team_confirmation` | `red_flags_structured` 是提案字段，公共契约未确认前不并入 `data/scenarios.json`；应用侧缺失时会自动跳过 |
| `prompts/scammer_v1.md` 的 R2 建议稿 | 建议稿，未合入 | 阶段轮数上限与收尾约束待真实模型重跑验证；现行文件不含该建议 |
| 20 条 Gold 的真实模型一致率 | 未执行 | 本地无可用 Key；不得把“规则链路通过”写成“真实模型一致率≥80%” |
| 三类场景的“真实案例来源” | 采用公开手法模式，未引用具体个案 | 见 `docs/content_sources.md`；不编造案件、地区、学校或当事人 |

## 关联文档

- `docs/content_sources.md`：三类场景的公开来源与改编边界。
- `docs/risk_taxonomy.md`：8 个风险标签口径、严重度与评分差异。
- `docs/calibration.md`：20 条 Gold、3 次波动、P95 的真实模型验收方法。
- `docs/人工待办清单.md`：提交、备份、内测、录屏、彩排等人工事项。

## 回溯与校验

- 版本回溯：`git tag -n`；v1.1 对应提交见 `RELEASE.txt`，内容资产与 v1.0-content 相同。
- 内容安全：`python scripts/check_content_claims.py`；全部场景使用【虚构占位】，无真实账号、链接、二维码、电话。
- 隐私：`python scripts/verify_release.py --tag v1.1` 的隐私检查 0 命中；提交包不含 `data/app.db`。
- 改内容后：先跑 `python scripts/check_content_claims.py`，再跑 `python -m pytest -q`；不要手工覆盖 tag。
