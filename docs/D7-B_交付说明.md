# D7-B 交付说明

> 版本：v1.0 ｜ 日期：2026-12-06 ｜ 负责人：B（HeheLiu2126）
> 范围：D7 内容归档批次（26 个 URL 附件＋本地 D7B docx v1.0＋本地 docs/content_changelog.md）。
> 纪律：B 线只用现有 feat/b-knowledge，不新建分支、不建交付 PR、不操作 develop；合入归 A。公共文件不整份覆盖；未验收不写已通过；推送逐字节回读核验。

## 一、附件验明（26 件）

文件名与内容严重串名（延续 D6 模式），逐件按内容＋LF 归一 blob SHA 识别；对照基线 develop = c8418466（tag v1.0）。

| # | 附件名 | 实际内容 | LF SHA前12 | 处理 |
| --- | --- | --- | --- | --- |
| 01 | download | .env.example 旧版 | 9a0bc3a0 | 拒（develop ea60ef6f） |
| 02 | README.md | .gitignore 缩水版 | 2ce0b5a0 | 拒（develop c5724e80） |
| 03 | __init__.py | core/README.md（D1–D7） | 893b7adb | 拒（以 develop 现行 core/README 为准） |
| 04 | judge.py | core/__init__.py | 9d984640 | 与 develop 相同，无需入库 |
| 05 | llm.py | core/analyze.py D4 旧评分 | 0f86a716 | 拒（旧口径） |
| 06 | knowledge.json | core/judge.py D3 无兜底版 | 253fd00d | 拒（develop ba0aa661） |
| 07 | scenarios.json | core/llm.py D2 | 70faaa6d | 拒（develop 3b1172eb） |
| 08 | download (1) | knowledge.json 草稿 | a22fcb8e | 拒（develop 7ea08844） |
| 09 | content_changelog.md | data/scenarios.json 压缩版 | 8b2fcba8 | 拒（develop 4fa6e637） |
| 10 | facts.md | data/scenarios.schema.json 旧版 | 94a782c2 | 拒 |
| 11 | download (3) | changelog 表格式变体（v1/v2 五行） | 9dcaaf5e | 拒（与主文档第二章冲突；引用未入库的 tests/validate_archive.py） |
| 12 | CHANGELOG.md | facts.md 旧 12 项版 | 2cba09f0 | 拒（现行 22 项 f36d4133） |
| 13 | judge_v1.md | docs/regression.md 模板 | 0006f6ef | 拒（develop 5abbd70e） |
| 14 | run_regression.py | prompts/CHANGELOG 登记表 | 5f986576 | 拒（develop cc070cb3） |
| 15 | scan_privacy.py | prompts/judge_v1.md D1 契约 | 34993c27 | 拒（develop 80a5e1e1） |
| 16 | test_judge_mock.py | prompts/scammer_v1 技术占位 | 8644b229 | 拒（develop 022f62af） |
| 17 | test_judge_real.py | requirements.txt | 243f6131 | 拒（develop 02f018b0） |
| 18 | download (4) | scripts/archive_content.py（D7 新） | eb0aea79 | 收（修 1 处计数键后入库） |
| 19 | gold.jsonl | scripts/check_content_claims.py | c1e983fb | 与已入库相同，不重推 |
| 20 | regression_gold.py | scripts/run_regression.py | 24b91741 | 拒（依赖 develop 没有的 tests/validate_schema.py） |
| 21 | test_contracts.py | scripts/scan_privacy.py（D7 新） | a3b35f20 | 收（原样转 LF） |
| 22 | validate_archive.py | tests/test_judge_mock.py 旧版 | 7de51bf3 | 拒 |
| 23 | validate_debrief.py | tests/test_judge_real.py zip 版 | 7dfd5ef0 | 拒（develop dfaf9c2f） |
| 24 | validate_facts.py | tests/test_llm.py D2 | b3ad9f3b | 拒（develop e9da18e6） |
| 25 | validate_prompt_version.py | tests/gold.jsonl zip 样本 | bfa3f431 | 拒（develop 713760f5） |
| 26 | validate_schema.py | tests/regression_gold.py（D7 新） | 97103d70 | 收（原样转 LF，置 tests/） |

本地两件：验诈局_D7B_文案素材_v1.0.docx（180 块、11123 字，八章，已读）；docs/content_changelog.md（LF fec1ec3a，4061B，收为底稿、更正后入库）。真新资产仅 3 个脚本＋changelog 底稿；其余 22 件为旧版/串名/zip 生态，拒收留痕。

## 二、更正清单（对 develop 现行口径）

1. 协作基线：docx 写 develop=860ace4、main=94cd34c → 实测 develop=main=c8418466（tag v1.0），rc-v1.0=ce34cbd；B 同步前 HEAD=7ffd85b0。
2. 评分：旧 30/30/25/15 → 现行风险识别30／安全应对40／响应效率20／场景完成10、危险操作封顶40（core/analysis.py）。
3. git tag：【待确认】→ 实测回填 d1—d6 = rc-v1.0 / v1.0（两 tag 均含）；d7 = pending（本次交付未打 tag），不编造版本号。
4. risk_taxonomy.md：仓库无此独立文件 → 登记落点 prompts/judge_v1.md 第3节＋core/judge.py VALID_LABELS。
5. gold.jsonl“7字段”→ 实际字段 id/category/text/expected_labels，部分条另含 note/expected_evidence/scenario_id。
6. source_status 三值：develop scenarios.json 无该字段 → 虚构性由【虚构】占位与 debrief 承载、知识卡 tags 含 fictional_training_example；三值枚举注明为补充草案待群确认。
7. changelog d6 行“事实清单12项”→ 22 项（D6 实际交付）；补 PPT 逐页审核意见入链记录。
8. R4 由“待验证”改“已关闭（伪冲突）”、D2 衍文改“已关闭（develop 0 处）”，依据 develop prompts/CHANGELOG.md D5 校验附注。
9. 内测与版本：D6-C 最终数字表为演示数据 20 局（非真实内测），引用须注明；requirements.txt 仍 streamlit>=1.36 未固定（D7-C 未交付），保持待验证。
10. 官方出处两条于 2026-12-06 联网核验：公安部 2023-06-15 通报（含冒充电商物流客服典型案例四、刷单返利典型案例一、虚假网络贷款典型案例三）、南京市公安局 2026-11-02 家长群“李鬼老师”案；标题、日期、手法相符。链接置代码块，避免文案扫描误报为对外链接。
11. scripts/archive_content.py 修 1 处：_count_json_list 原按 dict+"cards" 计数，develop knowledge.json 顶层为列表导致计数 0；增加顶层列表分支后计数 12。其余字节与附件一致（LF＋结尾换行）。

## 三、验证记录（d7_verify 沙箱，develop 取证 c8418466）

- tests/validate_facts.py：OK 17 / FAIL 0 / 转述 3 / 待人工确认 2，退出 0。
- scripts/check_content_claims.py：扫 4 个 md（changelog、D7 内容交付、facts、Q&A），0 命中，退出 0。
- scripts/archive_content.py：待归档 9 文件；content/feed、summary、report、qa、pitch 5 项缺口如实记录（素材随 docx 归档、不在仓库）；隐私预检 0 命中；出包退出 0；计数场景 6 / 知识卡 12 / Gold 20 / 提示词 3。
- scripts/scan_privacy.py：扫提交包 11 个文本文件，0 命中，退出 0。
- tests/regression_gold.py --dry-run：20 条 Gold、system prompt 1193 字符、缺 Key 如实标注，退出 0；真实模型层未跑，一致率不写通过。
- 沙箱为本地 git init 仅用于脚本取版本信息（untagged@<commit> 如实记录），不代表仓库克隆。

## 四、同步与推送状态

- 开工同步：develop c8418466 领先 B 分支 7ffd85b0（D6 合并链已在 B）。同步采用 develop→feat/b-knowledge 的同步合并，只改 B 分支、不碰 develop；同步 PR#5 已由用户提交表单后合并（merge commit 4572558f）。
- 推送（同步完成后，4 提交）：c1 4ea13db1 docs/content_changelog.md＋docs/D7-B_内容交付.md；c2 a28771a7 scripts/archive_content.py＋scripts/scan_privacy.py；c3 b4a7b39f tests/regression_gold.py；c4 本说明。推送后逐文件回读 blob SHA 与本地比对。
- 不建交付 PR；合入 develop 与 main 由 A 执行（pytest 全绿加主流程手测后合 main）。

## 五、遗留与待群确认

red_flags_structured 兼容提案待三方确认；R2 建议稿待重跑；预留 3 类场景线赛后补；虚假奖学金公开来源待核验；D3 遗留验收 7 项由 C 线跑通后替换归档数字；真实内测计划赛后；d7 内容 tag 待 A 打后回填；GitHub 六项核对由用户亲自登录完成，本说明不声称已核对。
