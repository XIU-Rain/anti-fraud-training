# 验诈局 · 事实清单（D6-B，develop 现行口径）

> PPT、答辩与宣传里引用的数字一律以本表为准。出处指向 develop 实际文件；
> 标「待人工确认」的项没有真实记录，不得写成已完成。
> 核对基线：develop=56076d02（2026-12-05），B 线 D5 工作已合入 develop 与 main。
> 运行 `python tests/validate_facts.py` 可自动核验数据/代码类声称值。

| 事实项 | 声称值 | 出处 |
|---|---|---|
| 场景线条数 | 6 | data/scenarios.json（3 类骗局 × 基础/进阶 2 档） |
| 骗局类型数 | 3 | data/scenarios.json scam_type |
| 合法标签ID数 | 8 | core/judge.py VALID_LABELS |
| Gold标注条数 | 20 | tests/gold.jsonl |
| Gold构成 | 安全10/危险5/边界5 | tests/gold.jsonl category |
| 知识卡数量 | 12 | data/knowledge.json |
| 知识卡类别 | 6类×2 | data/knowledge.json category |
| 评分满分 | 100 | core/analysis.py MAX_SCORES 合计 |
| 风险识别 | 30 | core/analysis.py MAX_SCORES.risk_recognition |
| 安全应对 | 40 | core/analysis.py MAX_SCORES.safety_decision |
| 响应效率 | 20 | core/analysis.py MAX_SCORES.efficiency |
| 场景完成 | 10 | core/analysis.py MAX_SCORES.completion |
| 危险操作封顶 | 40 | core/analysis.py DANGER_CAP |
| 信息流条数 | 10 | data/feed_samples_d5_draft.json |
| 信息流比例 | 安全4/诈骗4/边界2 | data/feed_samples_d5_draft.json type（安全含正常服务3+真实安全1） |
| 轮次上限 | 基础10/进阶12 | data/scenarios.json max_turns |
| 分析状态 | 3态：pending/completed/failed | core/db.py analyses.status CHECK 约束 |
| 自动化测试 | 105 passed | docs/D5-日报_2026-12-04.md（A 实测，本脚本不复核） |
| 页面数 | 7 | docs/D5-日报_2026-12-04.md（A 实测，本脚本不复核） |
| 演示数据 | 2局：96分、86分 | docs/D5-日报_2026-12-04.md（reset_demo 种子数据，非真实内测） |
| 内测人数 | 待人工确认 | A 群里确认；当前无真实内测记录 |
| 用户满意度 | 待人工确认 | A 群里确认；当前无真实问卷 |

## 口径说明

- 评分四维名称以 develop `core/analysis.py` 为准：风险识别/安全应对/响应效率/场景完成（30/40/20/10），危险操作封顶 40。旧稿「安全决策30/核实意识25/沟通效率15」为 D4 前口径，已废弃。
- `tests/gold.jsonl` 字段为 id/category/text/expected_labels（部分条目另有 note/expected_evidence/scenario_id），**没有 source_status 字段**；虚构来源标注在知识卡 tags（均含 fictional_training_example）与场景话术【虚构占位】，引用时不要写成 gold 的 source_status。
- 8 个标签 ID 的权威出处是 `prompts/judge_v1.md` §3 与 `core/judge.py` VALID_LABELS；develop 根目录没有 risk_taxonomy.md。
- 知识卡 6 类中有 3 类（游戏账号交易/虚假奖学金/校园贷）暂无场景线；schema 预留枚举用词为「游戏装备低价交易/校园贷/助学金/冒充公检法」，两边命名对齐待群确认，答辩时说明口径差异即可。
- 「105 passed / 7 页 / 96 与 86 分」转述自 A 的 D5 日报（C 测试报告同载 105 passed），本脚本不重跑全量 pytest；演示分数为种子数据，不得表述为真实用户内测成绩。
- 内测尚未开展；录屏、RC 部署、内测为 D6 剩余人工事项（D5 日报）。

## 用法

```powershell
python tests/validate_facts.py            # 数据/代码类逐项核验，转述项单列
```

输出每项 OK / FAIL；存在 FAIL 时退出码 1。改数据或改评分权重后重跑，PPT 引用前重跑。
