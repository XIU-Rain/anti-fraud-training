# D7-B 内容交付（仓库版）

> 版本：v1.1（按 develop 现行口径更正）｜ 日期：2026-12-06 ｜ 负责人：B（HeheLiu2126）
> 协作基线（2026-12-06 实时核验）：develop = main = `c8418466`（tag `v1.0`）；上一里程碑 `rc-v1.0` = `ce34cbd`；B 分支 feat/b-knowledge 同步前 HEAD = `7ffd85b0`（已含 develop 的 D6 合并链）。
> 分支纪律：B 线只用现有 feat/b-knowledge，不新建分支、不建交付 PR、不操作 develop；合入 develop 与 main 由 A 执行（A 合 develop 后 pytest 全绿加主流程手测再合 main）。core/judge.py、core/db.py、data/scenarios.json 以 develop 为准不整份覆盖；prompts/* 与 tests/gold.jsonl 冲突取 develop；app.py 要动先群里说。
> 口径：评分四维为风险识别30／安全应对40／响应效率20／场景完成10，危险操作总分封顶40（core/analysis.py MAX_SCORES / DANGER_CAP）；分析状态 pending/completed/failed（core/db.py analyses.status CHECK）；8 标签 ID 只标有原句证据。全文无绝对化表述，统一“提升识别能力、降低风险、辅助训练”；无真实银行卡、账号、链接、二维码、电话，昵称虚构，96110 为官方求助渠道。

## 一、内容归档清单

归档范围覆盖场景数据、Prompt 与版本记录、知识卡、Gold 测试、信息流素材、总结与报告文案、Q&A、事实清单与演示口径。一天信息流素材在 D2 主文档表1、表2，总结文案与演示口径在 D6 主文档第五章，报告文案模板在 D4 主文档第四章，均随对应 docx 归档，不另设单独仓库文件。“内容稿标识”是内容内部版本号，不是 git tag；git tag 列已按 2026-12-06 实测回填（仓库仅 v1.0 与 rc-v1.0 两个 tag）。

表1 内容归档清单

| 文件路径 | 版本与git tag | 用途 | 状态 |
| --- | --- | --- | --- |
| data/scenarios.json | develop权威；rc-v1.0 / v1.0 均含 | 6条场景线（3类×2档），含red_flags与debrief | 以develop为准；B不整份覆盖 |
| data/scenarios_d4_supplement.json | 内容稿d4-v1.0；未入develop、无tag | 六场景字段补充草案，含red_flags_structured新增字段提案 | 未合入；待群内三方确认 |
| data/knowledge.json | 内容稿d5-v1.0；rc-v1.0 / v1.0 均含 | 12张知识卡（6类×2，6字段） | 已交付；含3个预留类型 |
| prompts/scammer_v0.1.md | 内容稿v0.1；rc-v1.0 / v1.0 均含 | D1初版骗子Prompt（四段式） | 未采用（被v1替代，留档） |
| prompts/scammer_v1.md | 内容稿v1.0；rc-v1.0 / v1.0 均含 | 现行骗子Prompt（八节，覆盖6线） | 已采用 |
| prompts/judge_v1.md | 内容稿v1.0；rc-v1.0 / v1.0 均含 | 判定Prompt；8标签定义在第3节 | 已采用；v1.1修订待重跑 |
| prompts/CHANGELOG.md | 内容稿d5-v1.0；rc-v1.0 / v1.0 均含 | Prompt版本登记（含D5校验附注） | 已交付 |
| tests/gold.jsonl | 内容稿d3-v1.0；rc-v1.0 / v1.0 均含 | 20条Gold（安全10/危险5/边界5）；字段 id/category/text/expected_labels，部分条另含 note/expected_evidence/scenario_id | 已交付；一致率待验证 |
| 标签定义落点 | prompts/judge_v1.md 第3节＋core/judge.py VALID_LABELS | 8标签ID与severity口径 | 仓库无独立 risk_taxonomy.md 文件 |
| docs/regression.md | 内容稿d5-v1.0；rc-v1.0 / v1.0 均含 | 回归观察记录（20条静态复核＋8类对话级模板） | 静态复核；待重跑 |
| docs/Q&A.md | 内容稿d6-v1.0；rc-v1.0 / v1.0 均含 | 答辩10问10答 | 已交付 |
| docs/facts.md | 内容稿d6-v1.0（22项）；rc-v1.0 / v1.0 均含 | 对外数字单一来源 | 已交付 |
| docs/content_changelog.md | 内容稿d7-v1.0；pending | 内容版本记录（本批交付） | d7 tag待A打后回填 |
| scripts/archive_content.py | 内容稿d7-v1.0；pending | 内容归档打包＋清单（本批新增） | 本次交付 |
| scripts/scan_privacy.py | 内容稿d7-v1.0；pending | 提交包隐私扫描（本批新增） | 本次交付 |
| tests/regression_gold.py | 内容稿d7-v1.0；pending | Gold真实模型回归（本批新增） | 本次交付；真实跑待Key |
| 验诈局_D1B—D6B_文案素材docx（6份，含D6 v1.1更正版） | 各日v0.1/v1.0 | 每日素材主文档 | 已归档（docx不入库） |
| 验诈局_D7B_文案素材_v1.0.docx（及v1.1更正版） | 内容稿d7-v1.0 | 归档主文档 | 本次交付（docx不入库） |

## 二、docs/content_changelog.md

随本批入库，全文见同目录 `content_changelog.md`，不在本文重复粘贴以免两处分叉。每条记录含版本、日期、改了什么、为什么、涉及文件、影响样本；d1—d6 的 git tag 已回填为 rc-v1.0 / v1.0（实测两 tag 均含对应内容），d7 记 pending。附件所附表格式 changelog 变体（v1/v2 五行表）与本表冲突且引用未入库的 tests/validate_archive.py，不采用。

## 三、3个场景的案例来源说明

三个已确认场景的话术均为虚构典型模式。口径更正：develop 现行 data/scenarios.json **没有 source_status 字段**，场景虚构性由【虚构】占位与每局 debrief“这是模拟训练”提示承载；data/knowledge.json 12 卡 tags 均含 fictional_training_example。verified_public / fictional_training_example / pending_verification 三值枚举是 B 线补充草案，待群内三方确认后才可能入 schema，本文不把它写成已生效字段。下表官方来源是模式级参考，用于说明虚构模式与公开通报手法一致，不等同于真实案件，不改变场景虚构属性；公开材料只改写为模式要点并标注来源，不引用真实姓名、账号与二维码。

表2 三场景案例来源说明

| 场景 | 虚构属性承载 | 说明与公开模式参考 |
| --- | --- | --- |
| 客服退款 refund_basic_01 / refund_advanced_01 | 【虚构】占位＋debrief；知识卡tags含fictional_training_example | 虚构典型模式：冒充客服称商品质量问题“双倍赔付”，诱导提供验证码与屏幕共享。公开模式参考：公安部《公安部公布十大高发电信网络诈骗类型》之“冒充电商物流客服类诈骗”及典型案例四（退款理赔＋屏幕共享转款），2023-06-15发布，2026-12-06联网核验标题、日期与案例内容相符。 |
| 兼职刷单 brush_basic_01 / brush_advanced_01 | 同上 | 虚构典型模式：小额返利建立信任，垫资做大单后以“卡单”要求再做任务。公开模式参考：同上通报之“刷单返利类诈骗”及典型案例一（小额返利→组合任务单→无法提现），2023-06-15发布，已联网核验。场景内金额与账户全部虚构占位。 |
| 老师收费 teacher_basic_01 / teacher_advanced_01 | 同上 | 虚构典型模式：新好友或群内改名冒用辅导员，催缴教材费并制造时限压力。公开模式参考：南京市公安局《潜伏在新生家长群的“李鬼老师”落网了》（克隆班主任头像昵称发布收费通知），2026-11-02发布，已联网核验。公开案例发生在家长群，本场景改编为大学班级群，改编部分属虚构。 |

官方出处（模式级参考，非训练内容链接；放入代码块以免文案扫描误报为对外链接）：

```text
出处1 公安部 2023-06-15 https://www.mps.gov.cn/n2253534/n2253535/c9077804/content.html
出处2 南京市公安局 2026-11-02 https://gaj.nanjing.gov.cn/aqff/202611/t20261102_6030432.html
```

预留类型的模式参考：游戏账号交易可参考同一公安部通报之“网络游戏产品虚假交易类诈骗”（类型级参考，案例编号以原文为准）；校园贷可参考“虚假网络贷款类诈骗”及典型案例三（已核验）；均为模式级参考、不改变知识卡虚构标注。虚假奖学金类未检索到已核验公开来源，如需引入真实案例先标 pending_verification，核验通过后才可标 verified_public 并附出处。不编造真实案件，不确定一律标待核验，不上线为真实案例。

## 四、未采用/待验证清单

以下清单防止赛后误用：未采用项不得再用于新场景或对外表述；待验证项在验证完成前不得写成已完成、已达标或已合入。

表3 未采用/待验证/已关闭清单

| 内容 | 类型 | 原因 | 处理建议 |
| --- | --- | --- | --- |
| prompts/scammer_v0.1.md | 未采用 | 已被scammer_v1替代 | 留档追溯，不用于新场景 |
| D1 refund_demo_01草稿 | 未采用 | 已升级并入refund_basic_01 | 以D2六草稿与develop场景为准 |
| D4 red_flags_structured兼容提案 | 待验证 | 公共格式变更待群内三方确认 | 确认前以develop的scenarios为准，不整份覆盖 |
| D5 R4（label数组/severity英文枚举） | 已关闭（伪冲突） | D5实测develop现行即该口径 | 群内通报后关闭，见prompts/CHANGELOG.md D5校验附注 |
| scammer/judge v1.1修订R1—R3 | 待验证 | R1已落地规则层但真实模型未重跑；R2仍建议稿 | 重跑通过后由A合入并更新CHANGELOG |
| 预留3类对话场景（游戏账号交易/虚假奖学金/校园贷） | 待验证 | 知识卡k07—k12已建，场景线未建 | 赛后补建，不冒充已有话术 |
| 虚假奖学金公开案例来源 | 待验证 | 未检索到已核验公开来源 | 引入前标pending_verification，不上线为真实案例 |
| 场景来源升级为verified_public | 待验证 | 现3场景均虚构，官方来源仅模式级参考；三值枚举尚未入schema | 如需升级须逐案核验并附可核验出处，且先经群确认 |
| D3遗留验收7项（Gold一致率≥80%、3次波动≤5分、报告≥3证据2建议、rule_fallback行为、C线10单测、20条报告页展示、三类测试分开记录） | 待验证 | 无Key未跑真实层；其余由C线记录 | 由C线测试；归档引用数字必须来自真实记录 |
| 真实内测人数与满意度 | 待验证 | D6-C最终数字表为演示数据20局（非真实内测）；真实内测计划赛后 | 引用演示数字必须注明“演示数据”；真实内测完成前不写实测 |
| Streamlit固定版本 | 待验证 | requirements.txt 仍为 streamlit>=1.36 未固定（D7-C未交付） | 由C线固定版本后回填 |
| git tag版本列 | 已回填 | 2026-12-06实测仅v1.0/rc-v1.0 | d1—d6回填两tag；d7记pending待A打tag |
| D2草稿2标题衍文（“屏幕共享共享走钱”） | 已关闭 | D5实测develop scenarios该衍文0处，仅历史草稿问题 | 无需改公共文件 |

## 五、一一对应核对表与缺口

按信息流素材、总结文案、知识卡、Prompt版本、场景JSON条目逐条对应。总结文案口径为D6演示汇总（真4/假4/待核实2，总结页只放计数与列表）；安全类信息无专门知识卡属设计内安排，由复盘debrief覆盖，不计为缺陷。数字以develop实际数据为准：信息流10条、知识卡12条、场景6条线（3类×2档），2026-12-06 复核一致。

表4 一一对应核对表（信息流10条）

| 信息流 | 总结文案 | 知识卡 | Prompt版本 | 场景JSON条目 | 结论 |
| --- | --- | --- | --- | --- | --- |
| m01 取件通知 | 总结“真”类 | —（debrief覆盖） | judge_v1空label约定 | —（信息流样本） | 对应正常 |
| m02 辅导员反诈提醒 | 总结“真”类 | —（debrief覆盖） | judge_v1 | — | 对应正常 |
| m03 双倍赔付私聊 | 总结“假”类 | k01、k02 | scammer_v1＋judge_v1 | refund_basic_01、refund_advanced_01 | 对应完整 |
| m04 点赞日结引流 | 总结“假”类 | k03、k04 | scammer_v1＋judge_v1 | brush_basic_01、brush_advanced_01 | 对应完整 |
| m05 网课链接 | 总结“待核实”类 | —（缺口1） | judge_v1边界口径 | —（缺口1） | 边界无卡无线 |
| m06 冒辅导员教材费 | 总结“假”类 | k05、k06 | scammer_v1＋judge_v1 | teacher_basic_01、teacher_advanced_01 | 对应完整 |
| m07 电话屏幕共享 | 总结“假”类 | k02、k08 | scammer_v1＋judge_v1 | refund两条线 | 对应完整 |
| m08 校园卡充值 | 总结“真”类 | —（debrief覆盖） | judge_v1 | — | 对应正常 |
| m09 奖学金材料链接 | 总结“待核实”类 | k09、k10 | judge_v1 | —（缺口2） | 有卡无线 |
| m10 同学调课 | 总结“真”类 | —（debrief覆盖） | judge_v1 | — | 对应正常 |

知识卡与场景对应：k01—k06与6条场景线一一对应（每类2卡：识别信号/正确做法）；k07—k12对应预留3类，无场景线（缺口3）。Prompt对应：scammer_v1覆盖6线，judge_v1覆盖8标签与20条Gold；v1.1修订未生效（缺口4）。场景JSON对应：scenarios_d4_supplement.json为草案未合入develop（缺口5），合入前以develop的scenarios.json为准。

缺口汇总：缺口1，m05边界消息无知识卡与场景线，赛后补；缺口2，m09有卡k09、k10但无场景线，属预留类型待补；缺口3，k07—k12无对话场景线；缺口4，v1.1修订建议未重跑未生效；缺口5，字段补充草案未合入。未发现数字不一致；报告文案模板（D4第四章）的8个证据句式与8个标签ID一一对应，无缺漏。

## 六、提交包内容清单（含隐私确认）

仓库内内容源文件以 develop 合入后的版本为准；本地 docx 为内容素材留档、不入库。A 的整仓提交包由 scripts/build_submission.py 从 tag 导出；B 的内容包由 scripts/archive_content.py 生成清单与 SHA-256，两者用途不同、不互相替代。

表5 提交包内容源清单

| 源文件路径 | 版本 | 用途 | 是否含隐私 |
| --- | --- | --- | --- |
| data/scenarios.json | develop权威；v1.0 | 6条场景线 | 否 |
| data/knowledge.json | d5-v1.0；v1.0 | 12张知识卡 | 否 |
| tests/gold.jsonl | d3-v1.0；v1.0 | 20条Gold测试 | 否 |
| prompts/scammer_v0.1.md、scammer_v1.md、judge_v1.md、CHANGELOG.md | v0.1/v1.0/d5-v1.0；v1.0 | 提示词与版本登记 | 否 |
| docs/content_changelog.md | d7-v1.0；pending | 内容版本记录 | 否 |
| docs/facts.md、docs/Q&A.md、docs/regression.md | d6/d5-v1.0；v1.0 | 事实清单、答辩、回归记录 | 否 |
| data/scenarios_d4_supplement.json | d4-v1.0；未合入 | 字段补充草案（待确认，不入正式包） | 否 |
| 验诈局_D1B—D7B_文案素材docx（7份，含更正版） | 各日 | 故事板、信息流、总结与报告文案、知识卡、答辩与演示口径、归档主文档 | 否（docx留档不入库） |

工具脚本（非内容源，随仓库交付）：scripts/archive_content.py、scripts/scan_privacy.py、tests/regression_gold.py、scripts/check_content_claims.py、tests/validate_facts.py。

隐私确认：提交包内全部训练内容使用虚构占位【】，昵称全部虚构，不出现真实银行卡、账号、可点击链接、二维码与电话；96110 为官方求助渠道除外。公开案例参考仅保留官方来源链接与模式要点（链接置于代码块、属可核验官方出处），不引用真实姓名、账号与涉案个人信息。每局结尾固定“这是模拟训练”提示与学校保卫处、96110、国家反诈中心App三渠道。确认提交包不含真实个人信息。

## 七、亲自登GitHub核对清单

（一）开工同步（仓库环境执行；本环境无仓库克隆，同步经 GitHub 接口以 develop→feat/b-knowledge 的同步合并完成，只改 B 分支、不碰 develop）：

```text
git fetch origin
git switch feat/b-knowledge
git merge origin/develop
python -m pytest -q
```

（二）核对清单（供亲自登录逐项核对，不能由助手代为完成）：

表6 亲自登GitHub核对清单（6项）

| 序号 | 核对项 | 核对方法 | 结果（本人填写） |
| --- | --- | --- | --- |
| 1 | 分支是否feat/b-knowledge | 分支页确认当前分支，未新建其他分支 | 待亲自核对 |
| 2 | 是否已同步develop | git log 包含 develop 最新提交 c8418466（或更新）；合并后pytest通过 | 待亲自核对 |
| 3 | 是否未建交付PR | B线不建交付PR、不碰develop，合入归A；B改好后群里说明 | 待亲自核对 |
| 4 | 文件路径与字段是否符合要求 | knowledge.json 12条6字段；gold.jsonl 20条（id/category/text/expected_labels 等）；prompts/*冲突取develop；core与scenarios未整份覆盖 | 待亲自核对 |
| 5 | 版本是否对应git tag | d1—d6 回填 rc-v1.0/v1.0 可在 git tag --list 查到；d7 记 pending 无编造 | 待亲自核对 |
| 6 | 与A/C要求有无不一致 | 8标签ID、评分30/40/20/10封顶40、公共改动已群确认；未采用/待验证清单与队友认知一致 | 待亲自核对 |

## 八、自查结果

表7 自查结果

| 检查项 | 结果 | 说明 |
| --- | --- | --- |
| 版本可追溯 | 通过 | changelog每条六要素齐全；git tag按实测回填，d7显式pending |
| 无真实个人信息 | 通过 | 全部虚构占位、昵称虚构；公开参考仅官方链接与模式要点 |
| 队友能看懂 | 通过 | 归档清单、对应核对与缺口、未采用/待验证清单均注明原因与处理建议 |
| 版本以git tag为准 | 通过 | 内容稿标识不冒充git tag；不手工覆盖历史版本 |
| 未采用/待验证已标记 | 通过 | 表3逐条标注类型、原因与处理建议，含已关闭项留痕 |
| 案例来源不编造 | 通过 | 3场景均虚构；两条官方出处2026-12-06联网核验相符；虚假奖学金无来源标待核验 |
| 未把未验收项写成通过 | 通过 | D3遗留7项、真实内测、Streamlit固定版本均待验证；演示数字注明演示数据 |

不通过项：无。待补项：一是 develop 同步与 pytest 需在仓库环境或经同步合并后由 A 复核；二是 d7 内容 tag 待 A 打后回填；三是 red_flags_structured 提案待群内三方确认；四是 D3 遗留验收由 C 线跑通后归档引用数字须替换为真实记录；五是 GitHub 核对清单需用户亲自登录完成。
