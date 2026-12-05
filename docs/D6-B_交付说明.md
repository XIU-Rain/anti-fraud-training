# D6-B 交付说明（验诈局 · 内容与答辩准备）

- 日期：2026-12-05
- 分支：feat/b-knowledge（B 线唯一工作分支，不新建分支）
- 核对基线：develop=56076d02、main=e459c8b0；B 线 D5 全部工作已由 A 零冲突合入 develop 与 main
- 任务来源：D5 日报给 B 的 D6 任务 = 答辩 Q&A 10 题、事实清单、审 A 的 PPT；D6 代码冻结只修 P0
- 本批性质：纯内容＋只读校验脚本，不改任何公共代码/数据文件

## 一、22 个附件验明结果（文件名与内容严重串名，逐件按内容识别）

| 序号 | 附件文件名 | 实际内容 | blob前8位 | 处理 |
|---|---|---|---|---|
| 01 | download | .env.example 旧版（689B） | 9a0bc3a0 | 拒：develop 为 ea60ef6f（583B） |
| 02 | README.md | .gitignore 缩水版（627B） | c74625c7 | 拒：develop 为 c5724e80（4830B） |
| 03 | __init__.py | core/README.md 旧版 | a7d57120 | 拒：develop 为 ed2605e6 |
| 04 | judge.py | core/__init__.py（39B） | 9d984640 | 与 develop 相同，无需动 |
| 05 | llm.py | core/analyze.py D4 旧评分版 | 0f86a716 | 拒：develop 已改名 analysis.py 且评分已改 |
| 06 | knowledge.json | core/judge.py D3 无兜底版 | 253fd00d | 拒：develop 为 ba0aa661（含 rule_fallback） |
| 07 | scenarios.json | core/llm.py D2 版 | 70faaa6d | 拒：develop 为 3b1172eb |
| 08 | download (1) | knowledge.json k-refund-01 草稿 | a22fcb8e | 拒：develop 为 7ea08844（12卡正式版） |
| 09 | facts.md | scenarios.json 压缩旧版 | 8b2fcba8 | 拒：develop 为 4fa6e637 |
| 10 | regression.md | scenarios.schema.json 旧版 | 94a782c2 | 拒：develop 为 7ae855f5 |
| 11 | CHANGELOG.md | docs/facts.md 事实清单原稿（1737B） | 2cba09f0 | 收：真新资产，按 develop 更正后入库 |
| 12 | judge_v1.md | regression 模板 zip | 0006f6ef | 拒：develop 已有 5abbd70e |
| 13 | test_judge_mock.py | prompts/CHANGELOG zip 伪造登记表 | 5f986576 | 拒：develop 为 cc070cb3 |
| 14 | test_judge_real.py | judge_v1.md D1 旧契约 | 34993c27 | 拒：develop 为 80a5e1e1 |
| 15 | test_llm.py | scammer_v1.md 技术占位版 | 8644b229 | 拒：develop 为 022f62af |
| 16 | download (4) | requirements.txt（186B） | 243f6131 | 拒：develop 为 02f018b0（183B，含 pytest） |
| 17 | regression_gold.py | scripts/check_content_claims.py（8405B） | c1e983fb | 收：真新资产，纯标准库只读扫描，逐字入库 |
| 18 | test_contracts.py | scripts/run_regression.py | 24b91741 | 拒：依赖 develop 不存在的 tests/validate_schema.py |
| 19 | validate_debrief.py | test_judge_mock.py 旧版 | 7de51bf3 | 拒：旧 zip 生态 |
| 20 | validate_facts.py | test_judge_real.py zip 版 | 7dfd5ef0 | 拒：develop 已有 B 版 dfaf9c2f |
| 21 | validate_gold.py | test_llm.py D2 版 | e9da18e6 | 拒：develop 同名文件更新 |
| 22 | validate_schema.py | gold.jsonl g-00x zip 样本集 | bfa3f431 | 拒：develop 为 713760f5（20条正式版） |

结论：22 件中仅 2 件真新资产（11 事实清单、17 文案扫描脚本），1 件与 develop 相同（04），其余 19 件为旧版或 zip 生态文件，一律不入库，避免覆盖 develop 现行文件。本地另附 Q&A.md 原稿与 D6B docx（七章文案），均按 develop 更正后转换入库。

## 二、对原稿的更正清单（以 develop 56076d02 取证为准）

1. 评分口径：旧稿「风险识别30/安全决策30/核实意识25/沟通效率15」→ develop 现行「风险识别30/安全应对40/响应效率20/场景完成10」，封顶40不变；出处改 core/analysis.py MAX_SCORES/DANGER_CAP。涉及 Q2、facts 评分行、内容交付第六章核对项6。
2. gold 来源标注：develop tests/gold.jsonl 无 source_status 字段；Q3/Q9/追问3 的证据改引 knowledge.json 12卡 tags（均含 fictional_training_example）与场景【虚构占位】；source_status 三值机制注明属于补充草案。
3. 标签出处：develop 根目录无 risk_taxonomy.md；Q1 与 facts 改引 prompts/judge_v1.md §3 与 core/judge.py VALID_LABELS。
4. 预留类型：删除「judge_v1.md 第二节」错误出处；改为「知识卡6类含3类暂无场景线，命名与 schema 预留枚举（游戏装备低价交易/校园贷/助学金/冒充公检法）对齐待群确认」。
5. facts.md 由 12 项扩为 22 项（补评分四维/封顶/Gold构成/信息流/轮次/分析状态/测试数/页面数/演示数据），并新写 tests/validate_facts.py——原稿引用该脚本但任何附件与 develop 均不存在。
6. 基线更新：860ace4/94cd34c → 56076d02/e459c8b0；注明 B 线 D5 已合入 develop 与 main。
7. 核对清单项4「gold 20条7字段」改为「id/category/text/expected_labels 必有，部分条目另有 note/expected_evidence/scenario_id」；Q5「框架版本待验证」改为 requirements.txt 声明 streamlit>=1.36。
8. Q2/Q7 答案修剪至95字内（30秒口径）；PPT 假设示例对照表置于代码块内，避免文案扫描把示例当违规命中。

## 三、本地验证（真实运行记录）

环境：Windows 本机 venv（Python 3.11，pytest/jsonschema 可用）；沙箱 d6_verify 使用 develop 原版 core/judge.py、core/analysis.py、core/db.py 与 B 线已入库数据。

1. `python tests/validate_facts.py`：OK 17 / FAIL 0 / 转述 3 / 待人工确认 2，退出码 0。17 项数据/代码类声称值与 develop 实际文件逐项一致。
2. `python scripts/check_content_claims.py`：扫描 4 个 md（Q&A/facts/内容交付/交付说明），0 命中，退出码 0；报告运行时生成于 docs/content_claims_report.json，不随包入库。
3. Q&A 字数复核：10 答均 ≤95 字、≤3 句（Q2 修剪后约85字、Q7 约93字）。
4. 两个新脚本文件名不以 test_ 开头，pytest 不会误收集；validate_facts 纯标准库＋仓库内 import，不联网。
5. 未跑全量 pytest 与真实模型：本环境无仓库克隆与 API Key；「105 passed」转述自 A 的 D5 日报与 C 测试报告，不冒充本环境实测。

## 四、上传范围与提交计划（6 文件，全部新增，零公共文件改动）

| 文件 | 说明 |
|---|---|
| docs/Q&A.md | 答辩10问10答（develop 口径更正版） |
| docs/facts.md | 事实清单22项（17项可自动核验） |
| tests/validate_facts.py | 事实清单校验脚本（新写） |
| scripts/check_content_claims.py | 文案安全扫描（附件17逐字保留） |
| docs/D6-B_内容交付.md | docx 七章仓库版（更正后） |
| docs/D6-B_交付说明.md | 本说明 |

提交拆分：①Q&A＋facts＋validate_facts（答辩口径闭环）②check_content_claims（文案扫描）③两份交付文档。目标分支 feat/b-knowledge。B 线交付止于本分支推送，不建交付 PR、不操作 develop；合入 develop/main 由 A 按其规则执行。

本地随附产物：验诈局_D6B_文案素材_v1.1.docx（v1.0 的更正版，七章结构不变，供答辩准备使用，不入库）。

## 五、同步状态与推送顺序

- A 硬要求：每天开工先同步 develop 到自己分支。同步 PR #4（develop → feat/b-knowledge）已于 2026-12-05 合并，merge commit 5b2674d5，B 分支自此包含 develop 当前提交 56076d02，零冲突。
- 推送顺序：同步 PR 合并 → 推 D6 提交 → 回读 blob SHA 逐字节核验。本批按此顺序执行；B 线不建交付 PR、不操作 develop，合入 develop/main 由 A 负责，群通知稿已备。

## 六、未完成与待确认（不写成已完成）

1. 同步已完成（PR #4 合并）；D6 提交已推送 feat/b-knowledge；合入 develop/main 待 A 执行，B 线不建 PR、不碰 develop。
2. A 的 PPT 未收到：第三章为检查清单＋假设示例对照，拿到原文后逐条填入实际表述。
3. 待群确认：知识卡3个无场景线类别的命名与 schema 预留枚举对齐；supplement 34 vs 31 证据落点；feed 草稿正式入库；R2 重跑。
4. 真实模型 Gold 一致率与评分波动：无 Key 未跑，验收线（≥80%、≤5分）保持待验证。
5. 内测人数/满意度：无真实记录，待人工确认；录屏、RC 部署、内测为 D6 剩余人工事项。
6. 收工前用户亲自登 GitHub 按内容交付第六章6项清单核对，不能代核。
