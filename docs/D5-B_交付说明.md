# D5-B 交付说明

状态：2026-12-04 检查、整理与第二轮缺口补齐完成，**已上传 feat/b-knowledge 并回读核验**（9 文件远端 blob SHA 与本地逐字节一致）；同日完成旧分支 feat/b-content 独有资产并入（见第十节），信息流样本恢复 D2 原文；develop/main 未动，合入由 A 执行。
基线（实时核验）：develop=`860ace46350998ed20eae381fdfb7f53577b12e0`，main=`94cd34c02bacff1cf9aac61f24254877995e79c7`，feat/b-knowledge=`a108ff35c769c27abf2d61a80cb38d9b13eb51fc`（D4 知识卡草稿提交，尚未被 A 合入）。检查期间 develop/main 未变。

## 一、附件验明与采纳映射

| 附件 | 真实身份 | 结论 |
|---|---|---|
| new-chat/data/knowledge.json（7327B） | D5 12 卡草稿，与 docx 表 1 逐条一致 | 采纳；8 卡字数最小补足后 7435B |
| new-chat/regression.md（7800B） | D5 静态回归观察记录（20 条观察 + 8 类模板 + debrief + 信息流） | 采纳；原文不动，文末追加校验附注（9226B） |
| new-chat/prompts/CHANGELOG.md（1530B） | v1.1 建议稿变更记录（R1–R4） | 采纳；原文不动，文末追加校验附注（2890B） |
| 验诈局_D5B_文案素材_v1.0.docx | D5 内容交付稿（141 块 / 9 表） | 转为 docs/D5-B_内容交付.md；docx 二进制不上传 |
| 验诈局D5-B_知识卡与回归校验_2026-12-04.zip（32 文件） | 混合包：仅知识卡设计可作对照，其余为旧版/另一套生态 | 整体不采纳，逐件拒绝理由见第二节 |

## 二、zip 拒绝清单与理由（以 develop 为准）

| zip 内文件 | 拒绝理由 |
|---|---|
| core/analyze.py、judge.py、llm.py、__init__.py | 旧压缩变体，缺 develop 的 judge 重写接线与 llm 无代理修复；通知明令不整文件覆盖 |
| data/scenarios.json（5603B） | 压缩旧版；develop 为 19792B、6 场景 31 证据 |
| data/scenarios.schema.json（6684B） | 与 develop（6939B）不一致；公共契约以 develop 为准 |
| tests/gold.jsonl（6723B） | 完全不同样本集（g-001–020、dangerous/borderline 分类），且 g-011/012/014 标 source_status=verified_public 却无核验证据，违反"全部虚构训练示例"口径；develop gold 为准 |
| prompts/judge_v1.md（7283B）、scammer_v1.md（2407B） | D1 时期旧契约回退：双花括号变量、difficulty 1/2/3、默认 8 轮、9 条输出规则；develop 现行为单花括号、basic/advanced、10/12 轮、12 条规则 |
| prompts/CHANGELOG.md（1325B） | 虚构"版本登记表"：judge/scammer 首登记日期写 2026-11-30 与 git 历史不符，"scammer 由 C 线加载"与分工不符 |
| docs/regression.md（3914B） | 模板中预填无法核实的"Mock 63/63、3.3s"结果；不得把未验证数字当记录 |
| scripts/run_regression.py、test_judge_mock.py、test_judge_real.py、test_llm.py | 依赖 zip 自有 gold/scenarios/mock 生态，与 develop 契约不兼容；develop 已有三层脚本（test_llm --dry-run / test_judge_mock / test_judge_real） |
| tests/regression_gold.py、validate_debrief.py、validate_gold.py、validate_knowledge.py、validate_prompt_version.py、validate_schema.py | 同上，校验对象是 zip 的另一套数据（g-00x、63 断言 mock 等），整体不采纳 |
| README.md（12191B）、.gitignore（571B）、.env.example（689B）、requirements.txt（186B） | 重写/缩水回退（develop .gitignore 为 4830B）；A 线文件不动 |
| data/knowledge.json（4890B，k-refund-01 编号版） | 另一份草稿：类别虽与 schema 枚举一致，但无 fictional_training_example 标注、与 docx 口径不一致；仅留作类别命名对照 |

## 三、对采纳文件的整理动作（全部留痕）

1. **knowledge.json 字数补足**：docx 自定口径 title+safe_actions 合计 80–120 字，原稿 8 卡低于下限（72–79 字）。做 18 处最小限定词补足，语义不变，补足后 12/12 达标。原件保留在 new-chat/data 与 d5_review。差异如下：

| 卡 | 原文 | 改后 |
|---|---|---|
| k03 | 对“动动手指、日结”先打问号，小额返利是诱饵 | 对“动动手指、日结”的宣传先打问号，小额返利只是诱饵 |
| k03 | 也不帮对方拉人 | 也不帮对方拉人头 |
| k06 | 不向个人账户转账 | 也不向任何个人账户转账 |
| k07 | 账号交易走平台官方寄售渠道 | 账号交易只走平台官方寄售渠道 |
| k07 | 不交任何“保证金、解冻费、激活费” | 不交任何名目的“保证金、解冻费、激活费” |
| k08 | 警惕假“客服” | 警惕假冒“客服” |
| k09 | 奖学金以教务官网公示…为准 | 奖学金一律以教务官网公示…为准 |
| k09 | 凡要求交“手续费、保证金” | 凡要求先交“手续费、保证金” |
| k09 | 不信“内部名额、限时确认” | 不要信“内部名额、限时确认” |
| k10 | 材料通过学校官方系统提交，不点站外链接 | 材料一律通过学校官方系统提交，不点任何站外链接 |
| k10 | 拿不准当面问辅导员 | 拿不准就当面问辅导员 |
| k11 | 保持警惕 | 保持高度警惕 |
| k11 | 贷款走正规金融机构，看清费用与合同条款 | 贷款只走正规金融机构，看清各项费用与合同条款 |
| k11 | 不点短信、群聊里的贷款链接 | 不点短信、群聊里发来的任何贷款链接 |
| k12 | 不为“客服”提供验证码 | 不为任何“客服”提供验证码 |
| k12 | 避免债务滚动 | 避免债务越滚越大 |
| k12 | 陷入债务尽早告诉辅导员和家人 | 陷入债务要尽早告诉辅导员和家人 |

2. **CHANGELOG.md / regression.md**：原文一字未动，文末追加"校验附注（B 线对照 develop 实测）"，防止过时结论被误读。
3. **新增 tests/validate_knowledge_d5.py**：B 侧口径自查（12 卡 6×2、合法 ID、字数、来源标注、无真实联系方式、develop 加载器兼容），只读校验。
4. **新增 docs/D5-B_内容交付.md**：docx 转换版，表 1 用最终措辞，评分口径等更正处均有标注。
5. 包内 core/knowledge.py、tests/test_knowledge.py 为 develop 逐字副本（仅结尾换行差异），仅供本地验证，**不上传**（develop 已有）。

## 四、develop 实测校验（证据）

| 事项 | 实测结论 | 证据 |
|---|---|---|
| R1 安全关键词边界 | 已落地，无需再改 | develop prompts/judge_v1.md（blob 80a5e1e1）模板第 10–12 条 |
| R4 label/severity 口径 | 伪冲突：develop 即数组 + 英文枚举 | judge_v1.md 第 2 节；gold expected_labels 为数组、无 severity 字段 |
| 评分口径 | 现行 30/40/20/10，危险操作封顶 40；docx 头部 30/30/25/15 为旧口径 | A 提交 57aa39eb；app.py"旧评分口径（30/30/25/15）"提示 |
| gold 样本编号 | 现行 id 为 safe_01–10 / danger_01–05 / boundary_01–05；regression 引文为旧稿重构，非逐字 | develop tests/gold.jsonl（blob 713760f5）逐条读取 |
| g19 观察对象 | "内部培训名额＋high_return"不在现行 gold；danger_05 为名额施压、标签 urgency/off_platform | 同上 |
| debrief 信号数 | 现行 red_flags 6/6/5/5/4/5=31；docx 表 7/6/5/6/5/5=34 对应待确认 supplement | develop data/scenarios.json（blob 4fa6e637） |
| 预留类型 | schema 枚举 6 类：含游戏装备低价交易、校园贷 / 助学金、冒充公检法；与知识卡 3 个待补类别命名不一致 | develop scenarios.schema.json（blob 7ae855f5） |
| D2 标题衍文 | "屏幕共享共享走钱"在现行 scenarios.json 出现 0 次 | 全文检索 |
| 知识页渲染 | signals 按纯文本渲染，英文标签 ID 将原样显示；空状态示例用中文描述 | develop app.py 知识库页；core/report.py 已有 label_names 可映射 |

## 五、离线验证结果（2026-12-04）

| 检查 | 结果 |
|---|---|
| tests/validate_knowledge_d5.py | OK：12 卡、6 类 ×2、合法 ID、字数 80–120、来源标注、无真实联系方式、加载器 12/12 |
| develop 版 tests/test_knowledge.py | 6 passed |
| compileall（core、tests） | OK |
| 真实模型测试 | 未执行（本机无 Key，按团队安排）；回归重跑待执行，不写成已通过 |

## 六、待群内确认项（确认前以 develop 为准）

1. **待补类别命名**：知识卡用"游戏账号交易 / 虚假奖学金 / 校园贷"，schema 预留枚举为"游戏装备低价交易 / 校园贷 / 助学金 / 冒充公检法"。按 docx 约定不新造类型：请群里确认是对齐枚举改名，还是保留现名作为知识卡独立分类；冒充公检法已预留但暂无卡，是否补卡一并定。
2. **知识页英文 ID 展示**：建议 A 用 label_names 把 signals 映射为中文（代码已有该函数），或确认后由 B 把 risk_signals 转为中文描述、ID 移入 tags。
3. **R4 关闭通报**：实测为伪冲突，群内通报后关闭，无需迁移。
4. **R2 建议稿**：阶段轮数上限待有 Key 重跑验证后由 A 合并。
5. ~~回归样本映射~~ 已完成：regression.md 第七节给出按现行 gold 逐条重核的映射校正观察表（原稿与附注保留）。
6. **supplement 证据落点**（D4 遗留）：34 条草案证据与现行 31 条的统一仍待三方确认。
7. **信息流样本**：data/feed_samples_d5_draft.json 已恢复为 D2 逐字原文（docs/D2-B_内容交付.md 表1/表2，2026-12-04 旧分支并入时找到），不再是重建稿；正式并入 gold 或接入信息流功能前仍需三方确认。

## 七、上传记录（2026-12-04 已执行）

目标分支：**feat/b-knowledge**（基于 develop 860ace4，推送前实时核验 develop 未变，满足"提交必须包含 develop 当前提交"）。

提交：`d21dd3b0`（knowledge.json、feed_samples_d5_draft.json、CHANGELOG.md、R2 建议稿、两个自查脚本）→ `2063a650`（regression.md）→ `62523c2b`（交付说明、内容交付）→ 本状态更新提交。回读核验：9 文件远端 blob SHA 与本地 git hash-object 全部一致；分支上 develop 公共文件（scenarios/schema/supplement/gold/judge_v1/scammer_v1/test_knowledge）哈希未变。

| 上传文件 | 动作 |
|---|---|
| data/knowledge.json | 替换 D4 草稿为 D5 最终版（B 自有文件，尚未进 develop，不构成覆盖他人代码） |
| docs/regression.md | 新增（含第七节映射校正观察表） |
| prompts/CHANGELOG.md | 新增 |
| docs/D5-B_内容交付.md | 新增 |
| docs/D5-B_交付说明.md | 新增（本文件，上传前更新状态行） |
| tests/validate_knowledge_d5.py | 新增 |
| tests/validate_feed_d5_draft.py | 新增 |
| data/feed_samples_d5_draft.json | 新增（draft_pending_confirmation，待群确认） |
| docs/D5-B_prompt_R2_建议稿.md | 新增（建议稿，不改 develop prompts） |

不上传：core/、tests/test_knowledge.py（develop 已有）、docx、zip、原始附件、任何 develop 公共文件的改动。develop/main/A/C 分支不动，不开 PR，合入由 A 执行。

## 八、未完成项（如实保留）

- 真实模型测试与回归重跑（无 Key）；D3 遗留验收 7 项全部待测试/待验证（见内容交付第五节）。
- 第六节 1–6 项群内确认。
- regression 样本映射校正：已完成（regression.md 第七节）；danger_03 high_return 边界与 danger_05 语境观察项待重跑确认。

## 九、补全记录（2026-12-04 第二轮，B 线执行）

| 缺口 | 补全动作 | 产物 |
|---|---|---|
| 回归表样本映射未校正 | 按现行 gold 20 条逐条静态重核，产出映射校正观察表：A 组安全关键词边界（develop 规则 10–12 已覆盖，待重跑）／B 组 danger_03 high_return 独立变量（旧 g19 落点迁移）／C 组 danger_05 语境观察项；附旧 g 编号主题映射说明 | regression.md 第七节（原稿与附注保留） |
| 信息流 m01–m10 原文缺失 | 按抽查记录特征重建 10 条样本草稿，比例 3 正常服务／1 真实安全／4 诈骗／2 边界与记录一致，全部虚构占位，标 draft_pending_confirmation | data/feed_samples_d5_draft.json + tests/validate_feed_d5_draft.py |
| R2 仅一句话描述 | 落成可评审建议稿：基线节逐字引用＋建议增补条款＋与现行条款关系＋影响样本＋验证与回滚步骤 | docs/D5-B_prompt_R2_建议稿.md |

第二轮验证：validate_knowledge_d5 OK、validate_feed_d5_draft OK（10 条 3/1/4/2）、develop 版 test_knowledge 6 passed、compileall OK。真实模型重跑仍未执行（无 Key），不写成已通过。

## 十、旧分支并入记录（2026-12-04 第三轮，B 线执行）

背景：A 通知以 develop 为准、B 线只用 feat/b-knowledge；旧分支 feat/b-content 基于旧 main、不含 develop 860ace4，不能直接合入。经用户确认，把旧分支独有且与 develop 兼容的资产并入 feat/b-knowledge，旧分支随后完全冗余（删除仍需 A 点头，本轮未删）。

**并入 7 件（与旧分支远端 blob 逐字节一致，本地 git hash-object 核对 MATCH）**：

| 文件 | 性质 |
|---|---|
| docs/D2-B_内容交付.md | D2 文案档案（含 m01–m10 信息流原文表1/表2、六对话线、六场景草稿、骗子 Prompt v1） |
| docs/D3-B_交付说明.md | D3 修复与验证记录 |
| docs/D4-B_交付说明.md | D4 修复与上传记录 |
| docs/D4-B_内容交付.md | D4 内容交付（字段提案、结构化证据、Judge 规则、复盘模板） |
| tests/validate_scenarios.py | 场景数据校验（纯数据，沙箱实测 OK 6 场景 31 证据） |
| tests/validate_d4_supplement.py | 补充草案校验（只从 develop judge 导入常量，沙箱实测 OK 34 条） |
| scripts/test_judge_real.py | 真实模型测试脚本（develop judge 注释明写供其使用；沙箱 --dry-run OK gold=20 api_calls=0） |

**排除 3 件（与 develop 不兼容，搬过去会让 pytest 变红）**：tests/test_analyze_unit.py、scripts/test_judge_mock.py（导入 core.analyze，develop 已改名 analysis.py 且评分口径已改；develop 已有对应新版测试）；tests/test_llm_contract.py（依赖 develop 版 test_llm.py 已不存在的符号）。其余旧版公共文件一律以 develop 为准，不搬。

**验证方式**：本地沙箱放入 develop 原版 core/judge.py、tests/validate_gold.py、prompts/judge_v1.md（blob SHA 与 develop 逐一 MATCH）后实测三个候选脚本，全部通过；compileall OK。未跑真实模型（无 Key）。

**连带更正**：并入 D2 文档时发现 D5 抽查的 m01–m10 原文就在其中（表1/表2）。feed_samples_d5_draft.json 的 text 与 risk_signals 已替换为 D2 逐字原文与表2信号标注（第九节的重建稿废弃），basis 保留抽查依据；regression.md 附注第 5 条、内容交付第七节同步更正。validate_feed_d5_draft 重跑 OK（10 条 3/1/4/2）。

并入后 feat/b-knowledge 含 develop 全部提交 + D4 知识卡 + D5 九文件 + 本轮 7 件，B 线资产单分支收口；旧分支 feat/b-content 无剩余独有价值，可提请 A 删除。
