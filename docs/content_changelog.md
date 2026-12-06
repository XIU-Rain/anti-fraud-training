# 验诈局 · 内容版本记录（content_changelog）

口径：版本以git tag为准，版本混乱以git tag追溯，不手工覆盖历史版本。2026-12-06 经 GitHub 接口实测：仓库现有 tag 仅 v1.0（指向 c8418466）与 rc-v1.0（指向 ce34cbd）；d1—d6 内容均包含于这两个 tag，据此回填；d7 为本次交付、尚未进入任何 tag，记 pending，待 A 打 tag 后回填，不编造版本号。“内容稿标识”为内容内部标识，不是git tag。日期为冲刺计划日期（D1=2026-11-30至D7=2026-12-06），实际提交日期以git log为准。

## d1-v0.1（git tag：rc-v1.0 / v1.0 均含）
- 日期：2026-11-30（计划）
- 改了什么：3个故事板（客服退款、兼职刷单、老师收费）、refund_demo_01场景草稿、scammer_v0.1骗子Prompt（四段式）。
- 为什么：建立场景骨架与安全底线（虚构占位、模拟提示、学校保卫处/96110/国家反诈中心App三渠道）。
- 涉及文件：验诈局_D1B_文案素材_v0.1.docx、prompts/scammer_v0.1.md。
- 影响样本：3个场景草稿。

## d2-v1.0（git tag：rc-v1.0 / v1.0 均含）
- 日期：2026-12-01（计划）
- 改了什么：10条一天信息流（m01—m10）、6条对话线beats、6个场景草稿、scammer_v1（八节）；refund_demo_01升级并入refund_basic_01。
- 为什么：扩展为“大学生的一天”与基础/进阶两档难度，统一max_turns基础10、进阶12。
- 涉及文件：验诈局_D2B_文案素材_v1.0.docx、prompts/scammer_v1.md。
- 影响样本：m01—m10、6条场景线。

## d3-v1.0（git tag：rc-v1.0 / v1.0 均含）
- 日期：2026-12-02（计划）
- 改了什么：8个风险标签定义、judge_v1、3段few-shot、20条Gold（g01—g20）；确立空label约定与消息级severity取最高口径。
- 为什么：对齐B/C判定口径，提供可复现的测试基线。
- 涉及文件：验诈局_D3B_文案素材_v1.0.docx、prompts/judge_v1.md、tests/gold.jsonl。
- 影响样本：g01—g20（安全10、危险5、边界5）。
- 更正注：标签定义最终落在 prompts/judge_v1.md 第3节与 core/judge.py VALID_LABELS；仓库无独立 risk_taxonomy.md 文件，归档清单同步按此登记。

## d4-v1.0（git tag：rc-v1.0 / v1.0 均含）
- 日期：2026-12-03（计划）
- 改了什么：口径总表（草案评分30/30/25/15、危险操作封顶40）、六场景字段补充草案、Judge七条内容规则与样例、复盘文案模板、D3遗留验收对照；提出red_flags_structured新增字段（原red_flags不动）。
- 为什么：稳定展示与复盘字段；公共结构变更只出兼容提案，待群内三方确认。
- 涉及文件：验诈局_D4B_文案素材_v1.0.docx、data/scenarios_d4_supplement.json。
- 影响样本：6条场景线。
- 更正注：评分草案未采用；develop 现行 core/analysis.py 为风险识别30／安全应对40／响应效率20／场景完成10、危险操作总分封顶40，对外口径以现行代码为准。

## d5-v1.0（git tag：rc-v1.0 / v1.0 均含）
- 日期：2026-12-04（计划）
- 改了什么：12张知识卡（k01—k12）、regression.md（20条静态复核＋8类对话级观察模板）、Prompt v1.1修订建议（R1—R4）与CHANGELOG。
- 为什么：建立知识卡库与回归纪律。
- 涉及文件：验诈局_D5B_文案素材_v1.0.docx、data/knowledge.json、docs/regression.md、prompts/CHANGELOG.md。
- 影响样本：k01—k12；g01、g06、g19观察项。
- 更正注：R4 经 D5 实测为伪冲突（develop 现行即 label 数组＋severity 英文枚举），建议群内通报后关闭；R1 已落地、R2 仍为建议稿，见 develop prompts/CHANGELOG.md 的 D5 校验附注。

## d6-v1.0（git tag：rc-v1.0 / v1.0 均含）
- 日期：2026-12-05（计划）
- 改了什么：Q&A十问十答、事实清单22项、PPT审核检查清单与假设示例对照、3个评委追问角色扮演、“一天真假判断”演示口径、GitHub核对清单；后补 A 的8页PPT逐页审核意见（3处必改已由A修改）。
- 为什么：答辩准备，统一对外数字与口径，未验证项一律标注。
- 涉及文件：验诈局_D6B_文案素材_v1.0.docx（及v1.1更正版）、docs/Q&A.md、docs/facts.md、tests/validate_facts.py、scripts/check_content_claims.py、docs/D6-B_内容交付.md、docs/D6-B_交付说明.md。
- 影响样本：演示10条信息流。

## d7-v1.0（git tag：pending，本次交付未打tag）
- 日期：2026-12-06（计划）
- 改了什么：内容归档清单、本changelog（git tag已按实测回填）、3场景案例来源说明（附官方模式级参考，出处已联网核验）、未采用/待验证清单、一一对应核对表、提交包内容清单；新增内容归档打包脚本、提交包隐私扫描脚本、Gold真实模型回归脚本。
- 为什么：赛前归档，防止赛后误用未采用与未验证内容。
- 涉及文件：验诈局_D7B_文案素材_v1.0.docx（及v1.1更正版）、docs/content_changelog.md、docs/D7-B_内容交付.md、docs/D7-B_交付说明.md、scripts/archive_content.py、scripts/scan_privacy.py、tests/regression_gold.py。
- 影响样本：全部内容文件。

备注：scammer/judge v1.1为建议稿、未采用；未采用与待验证项详见D7主文档第四章。附件所附表格式changelog变体（v1/v2五行表）与本表口径冲突、且引用未入库的 tests/validate_archive.py，不采用。
