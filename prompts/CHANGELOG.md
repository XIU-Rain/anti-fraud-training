# prompts CHANGELOG

## v1.1（建议稿 · 2026-12-04 · 待重跑验证，未合入develop）
- 改了什么：R1 judge_v1第五节增补安全关键词边界（取件码、官方反诈提醒无索要动作不贴标签）；R2 scammer_v1第四节增补阶段推进与收尾约束（每阶段最多3轮，明确拒绝后2轮内收尾）；R3 术语统一与错别字校对（验证码、转账、屏幕共享、脱离平台、风险标签、证据、建议）。
- 为什么：回归静态复核发现g01、g06存在关键词误标风险；对话级“阶段卡住、太凶”需要可观察的推进规则；D5全文校对任务。
- 涉及文件：prompts/judge_v1.md、prompts/scammer_v1.md（均为建议稿，未改写develop现行文件）。
- 影响样本：g01、g06先行修改重跑；g19的high_return边界复核随后单独修改重跑；R2影响6条对话线。
- 回滚方式：git checkout origin/develop -- prompts/ 恢复现行版本；越改越差回滚上一版；冲突取develop。
- 待确认：R4 label数组与severity英文枚举同develop现行口径冲突，先群内三方确认，确认前以develop为准。

## v1.0（2026-12-02）
- 交付scammer_v1.md：四段式升级为八节，安全条款最高优先级；max_turns基础10轮、进阶12轮。
- 交付judge_v1.md：8标签ID、五字段输出、空label约定、消息级severity取最高值。

## v0.1（2026-12-01）
- 交付scammer_v0.1.md：四段式（系统角色、场景变量、禁止事项、结束条件）。
---

## D5 校验附注（2026-12-04 · B 线对照 develop 860ace4 实测追加，上方原文未改）

- R1 已落地：develop 现行 prompts/judge_v1.md 第五节模板第 10—12 条已覆盖“取件码/官方服务时效/反诈安全提醒含关键词不标”“单纯身份自称不标 impersonation”“role 不默认安全或风险”。R1 无需再改文件；g01/g06 类风险在规则层已消除，真实模型效果仍待重跑确认。
- R4 为伪冲突：实测 develop 现行 judge_v1.md 即“label 数组 + severity 英文 low/medium/high”；tests/gold.jsonl 用 expected_labels 数组、无 severity 字段（id 为 safe_01–10 / danger_01–05 / boundary_01–05）。D5 提示词口径与 develop 一致，R4 建议群内通报后关闭。
- R3 校对：develop 现行 data/scenarios.json 未检出“屏幕共享共享走钱”衍文（0 处），该问题仅存在于历史草稿，无需改公共文件。
- 评分口径更正：develop 现行四维为风险识别 30 / 安全应对 40 / 响应效率 20 / 场景完成 10，危险操作总分封顶 40（A 提交 57aa39eb 与 app.py 旧口径提示可证）；D5 文案稿头部“30/30/25/15”为旧口径，仅作历史记录。
- R2 仍为建议稿：develop 现行 scammer_v1.md 第四节无阶段轮数上限，R2 待重跑验证并经 A 合并后方可生效。
