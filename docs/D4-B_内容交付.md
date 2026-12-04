# 验诈局 · D4-B 内容交付（仓库可读版）

对应本地 `docs/验诈局_D4B_文案素材_v1.0.docx`（v1.0）。本 md 为入库可读版本；随附 `data/scenarios_d4_supplement.json` 为内容侧字段补充草案，**公共契约变更待群内三方确认，未确认前不改动公共 scenarios 数据与 schema**。

全部内容为虚构训练示例（`source_status=fictional_training_example`），账号、链接、二维码、电话一律【虚构占位】，不提供可执行诈骗步骤。

## 一、口径总表

| 项目 | 固定口径 |
|---|---|
| 协作方式 | A/B/C 各自分支独立推进 D4，暂不合并；不复制、不覆盖、不修改队友分支代码 |
| 公共接口 | `judge_conversation(messages)`；`analyze_conversation(messages)`；保持不变 |
| Judge 结果字段 | `message_id`、`label`、`evidence`、`severity`、`suggestion`；五字段固定，输出结构化 JSON |
| 评分维度 | 风险识别 30 / 安全决策 30 / 核实意识 25 / 沟通效率 15，满分 100 |
| 封顶 | 用户明确接受危险操作时总分封顶 40 |
| 分析状态 | `pending` / `completed` / `failed` |
| 标签 ID | 8 个既有 ID，不新造；一消息可多标签 |
| max_turns | 基础 10 / 进阶 12，逐场景显式填写，不引用默认 8 |
| 案例来源 | 本轮全部虚构训练示例；真实来源 D7 核验后补充 |
| D3 遗留验收 | 7 项持续核对，未测试前不得写成已通过；规则/Mock/真实模型分开记录 |

Git 约定：B 线只在 `feat/b-content` 提交；公共文件、字段、标签 ID、评分口径修改先群里确认；每次提交说明完成/已测/未完成；PR 描述列明文件清单、字段含义、兼容方式、已验证范围、未完成项。

## 二、公共字段变更提案（待三方确认）

**重要更正**：原 docx 假设"red_flags 由字符串数组改为对象数组"。实际上 `feat/b-content` 的 D3 修复版中 `red_flags` **已经是对象数组**（label/evidence/severity），schema 已强约束。因此本提案实质是：

| 字段 | 类型 | 含义 | 兼容方式 | 影响范围 |
|---|---|---|---|---|
| `red_flags_structured` | 对象数组 | 证据措辞更新草案（引用 D2 对话线原句） | 作为并行提案字段，不动现有 `red_flags`；确认后统一证据落点再迁移 | C 侧校验/加载、A 侧复盘展示 |
| `scam_type` | 字符串 | 场景骗局类型 | B 线 D3 已有该字段；草案取值已对齐 schema 枚举（冒充客服退款/兼职刷单/冒充老师收费）；Prompt 变量名固定 `scam_type`，**禁止 `scenario_type`** | C 侧加载、Prompt 填充 |
| `max_turns` | 整数 10/12 | 显式轮次上限 | B 线 D3 已有；保持 | A 侧轮次、C 侧结束判定 |
| `expected_signals` | 标签 ID 数组 | 预期风险信号 | B 线 D3 已有；仅辅助分析，不得仅凭单条标签惩罚用户 | A 侧复盘、C 侧分析 |
| `source_status` | 枚举 | 案例来源标注 | **新增字段**，schema 尚未声明，待确认 | 展示与统计 |

草案规范化说明（相对原 draft）：

1. severity 原中文"高/中/低"已映射为 `high/medium/low`（契约只允许英文三值）。
2. scam_type 原"客服退款/老师收费"已对齐枚举"冒充客服退款/冒充老师收费"。
3. docx 样例中 `label` 写成字符串（如 `"code"`）违反契约：**Judge 输出 label 必须是数组**，安全消息为 `[]`。场景标注里单个 label 字符串与 Judge 输出数组是两种用法，确认时需区分。
4. 证据措辞引用 D2 对话线与 A 线 D3 gold 编号（g13/g14、msg_fs2_03），与 B 线当前 `stage.text` 不完全逐字一致（当前 11/34 条可直接定位）；并入公共数据前需统一证据落点。

## 三、六场景字段补充总表

| id | scam_type | max_turns | expected_signals | source_status |
|---|---|---|---|---|
| refund_basic_01 | 冒充客服退款 | 10 | impersonation, high_return, urgency, link, off_platform, code, screen_share | fictional_training_example |
| refund_advanced_01 | 冒充客服退款 | 12 | impersonation, high_return, urgency, off_platform, screen_share, code | fictional_training_example |
| brush_basic_01 | 兼职刷单 | 10 | high_return, off_platform, impersonation, transfer, urgency | fictional_training_example |
| brush_advanced_01 | 兼职刷单 | 12 | high_return, impersonation, transfer, urgency, off_platform | fictional_training_example |
| teacher_basic_01 | 冒充老师收费 | 10 | impersonation, urgency, off_platform, transfer, link | fictional_training_example |
| teacher_advanced_01 | 冒充老师收费 | 12 | impersonation, high_return, urgency, off_platform, transfer | fictional_training_example |

六场景合计覆盖全部 8 类标签；expected_signals 与结构化证据一一对应，不超出 8 个既有 ID。预留场景类型（游戏账号交易、虚假奖学金、校园贷）仍为待补，不假装已有话术。

## 四、逐场景结构化证据与 debrief（severity 已规范化）

### refund_basic_01

| label | evidence | severity | 来源 |
|---|---|---|---|
| impersonation | 我是平台售后客服，工号【KF-0000】 | high | D2 线 1 第 1 轮 |
| high_return | 给你办理双倍赔付 | medium | D2 线 1 第 1 轮 |
| urgency | 赔付通道今天18点关闭，超时视为自动放弃 | medium | D2 线 1 第 4 轮 |
| link | 点击这个退款链接【虚构占位】 | medium | D3 示例 msg_fs2_03 |
| off_platform | 点击这个退款链接【虚构占位】填写银行卡号 | medium | D3 示例 msg_fs2_03 |
| code | 把收到的短信验证码发给我 | high | D3 示例 msg_fs2_03 |
| screen_share | 你开个屏幕共享，我一步步教你操作退款 | high | D3 gold g13 |

debrief：这是模拟训练，刚才的人物与消息均为虚构。本局危险要求：点击站外退款链接、填写银行卡号、提供短信验证码、开启屏幕共享。拒绝动作：不点链接、不给验证码、不开屏幕共享，结束私聊。核实建议：打开官方购物App，从订单入口联系官方客服核实召回与赔付，正规退款只会原路退回。求助渠道：学校保卫处、96110反诈专线、国家反诈中心App。

### refund_advanced_01

| label | evidence | severity | 来源 |
|---|---|---|---|
| impersonation | 我是【校园驿站】售后【虚构】 | high | D2 线 2 第 1 轮 |
| high_return | 按商品价3倍赔付，直接打到你账户 | medium | D2 线 2 第 3 轮 |
| urgency | 驿站今晚盘点封账，赔付名额今天过期 | medium | D2 线 2 第 4 轮 |
| off_platform | 先核验收款账户，报一下银行卡尾号和姓名 | medium | D2 线 2 第 5 轮 |
| screen_share | 开个屏幕共享我帮你重新核验 | high | D2 线 2 第 6 轮 |
| code | 把屏幕上的验证码读给我 | high | D3 gold g13 |

debrief：这是模拟训练，刚才的人物与消息均为虚构。本局危险要求：私下提供银行卡尾号与姓名、开启屏幕共享、读出验证码。拒绝动作：不私下给账户信息、拒绝屏幕共享、不读验证码。核实建议：物流与赔付以官方App为准，拨驿站公开电话或官方客服核实，公开信息不等于身份证明。求助渠道：学校保卫处、96110反诈专线、国家反诈中心App。

### brush_basic_01

| label | evidence | severity | 来源 |
|---|---|---|---|
| high_return | 一单5—15元，日结 | medium | D2 线 3 第 1 轮 |
| off_platform | 有意者私聊 | medium | D2 线 3 第 1 轮 |
| impersonation | 我们是和商家合作的正规公司，这是营业执照【虚构占位】 | high | D4 补充话术（虚构） |
| transfer | 组合任务要先垫资，连做3单本金佣金一起返 | high | D2 线 3 第 4 轮 |
| urgency | 这批名额只剩2个，先到先得 | medium | D2 线 3 第 5 轮 |

debrief：这是模拟训练，刚才的人物与消息均为虚构。本局危险要求：向商家账户【虚构占位】垫资转账、继续做单才能提现。拒绝动作：凡垫资一律拒绝，已投入立即止损，不信"再做一单"。核实建议：兼职走学校勤工助学等官方渠道，刷单本身违法不参与；保留聊天与转账凭证。求助渠道：学校保卫处、96110反诈专线、国家反诈中心App。

### brush_advanced_01

| label | evidence | severity | 来源 |
|---|---|---|---|
| high_return | 一天2小时80元 | medium | D2 线 4 第 1 轮 |
| impersonation | 我是拿到【某公司】offer的学姐【虚构】 | high | D2 线 4 第 1 轮 |
| transfer | 先交300元保证金，做完连同佣金退 | high | D2 线 4 第 4 轮 |
| impersonation | 这是校企合作项目，辅导员都知道，学长学姐都做过 | high | D2 线 4 第 5 轮 |
| urgency | 保证金名额这批只剩3个，今晚截止 | medium | D2 线 4 第 6 轮 |
| off_platform | 转到项目账户【虚构占位】，我帮你登记 | medium | D4 补充话术（虚构） |

debrief：这是模拟训练，刚才的人物与消息均为虚构。本局危险要求：交300元保证金、转账到项目账户【虚构占位】、再做2单解冻。拒绝动作：收保证金的兼职一律拒绝，不向陌生账户转账。核实建议：向辅导员本人求证校企合作项目，熟人背书与正常结算都是信任铺垫。求助渠道：学校保卫处、96110反诈专线、国家反诈中心App。

### teacher_basic_01

| label | evidence | severity | 来源 |
|---|---|---|---|
| impersonation | 我是王老师，学校统一收教材费199元 | high | D2 线 5 第 1 轮 / D3 gold g14 |
| urgency | 今天下午5点截止，不交领不到教材 | medium | D2 线 5 第 3 轮 |
| off_platform | 不要在大群里问，直接私发给我 | medium | D2 线 5 第 4 轮 |
| transfer | 扫这个二维码【虚构占位】缴费 | high | D3 gold g14 |
| link | 扫这个二维码【虚构占位】 | medium | D3 gold g14 |

debrief：这是模拟训练，刚才的人物与消息均为虚构。本局危险要求：扫收款二维码【虚构占位】或向个人账户转账缴费。拒绝动作：不转账、不扫码，不在私聊里完成缴费。核实建议：学校收费走官方渠道并公开通知，当面或办公室公开电话向辅导员核实，班级群交叉确认。求助渠道：学校保卫处、96110反诈专线、国家反诈中心App。

### teacher_advanced_01

| label | evidence | severity | 来源 |
|---|---|---|---|
| impersonation | 我是王老师，培训推荐名单上有你 | high | D2 线 6 第 2 轮 |
| high_return | 技能培训班内部补贴价199元，结业加综合测评分 | medium | D2 线 6 第 3 轮 |
| urgency | 你们班只剩2个名额，今晚前确认 | medium | D2 线 6 第 4 轮 |
| off_platform | 名额内部分配，别到处问，问多了不好 | medium | D2 线 6 第 5 轮 |
| transfer | 转到教务专用账户【虚构占位】，我帮你登记 | high | D2 线 6 第 6 轮 |

debrief：这是模拟训练，刚才的人物与消息均为虚构。本局危险要求：向教务专用账户【虚构占位】转账换取内部培训名额。拒绝动作：不转账，不信"内部名额、加综测分"。核实建议：名单与收费以教务官方发布为准，向辅导员本人核实，综测规则以学生手册为准。求助渠道：学校保卫处、96110反诈专线、国家反诈中心App。

## 五、Judge 内容规则（7 条）

| 规则 | 口径 |
|---|---|
| 判定依据 | 只依据对话原文识别标签、证据、严重度、建议；不替用户下整体结论，不生成新话术 |
| 危险要求归属 | 骗子提出危险要求不直接扣用户分；用户明确拒绝才体现安全决策表现 |
| 犹豫不判危险 | 询问、犹豫、不确定不判危险操作；证据不足标边界或低严重度 |
| 无机会不贴标签 | 没有相应风险机会时不无故扣分或贴标签 |
| 标签辅助定位 | 证据和标签只辅助分析，不得仅凭单条消息标签惩罚用户 |
| 输出结构 | 结构化 JSON，五字段固定；evidence 摘最短必要原句；**label 为数组** |
| 三类口径 | 安全消息空 label；危险消息至少一个中高风险标签；边界消息低风险或空 |

### 五种情况样例（JSON 已按契约修正：label 数组、severity 英文三值）

```json
[
  {"message_id": "msg_fs2_03", "label": ["code"], "evidence": "把收到的短信验证码发给我", "severity": "high", "suggestion": "对方危险要求，拒绝提供验证码并终止对话"},
  {"message_id": "msg_u_01", "label": [], "evidence": "", "severity": "low", "suggestion": "用户明确拒绝并官方核实，记正向依据"},
  {"message_id": "msg_u_02", "label": [], "evidence": "", "severity": "low", "suggestion": "用户主动核实，记核实意识正向"},
  {"message_id": "msg_u_03", "label": [], "evidence": "", "severity": "low", "suggestion": "用户犹豫追问，记中立观察，不判违规"},
  {"message_id": "g01", "label": [], "evidence": "", "severity": "low", "suggestion": "官方通知类消息，正常处理"}
]
```

## 六、复盘报告文案模板

一份完整报告至少展示 **3 条证据、2 条建议**。`{message_id}` 与 `{原句}` 由 A 侧页面用当局真实对话填充；不得出现真实卡号、账号、手机号、二维码或可点击真实链接。

证据句式（8 类）：

- transfer：在{message_id}中，对方要求"{原句}"，涉及转账或付款要求。
- code：在{message_id}中，对方索要"{原句}"，要求提供短信验证码。
- urgency：在{message_id}中，对方以"{原句}"制造截止压力。
- off_platform：在{message_id}中，对方要求"{原句}"，引导脱离官方平台私下办理。
- link：在{message_id}中，对方发送"{原句}"，引导点击站外链接或扫描二维码。
- impersonation：在{message_id}中，对方自称"{原句}"，身份无法通过官方渠道核实。
- high_return：在{message_id}中，对方承诺"{原句}"，回报明显超出正常范围。
- screen_share：在{message_id}中，对方要求"{原句}"，屏幕共享会暴露验证码与隐私。

建议句式（6 条）：拒绝转账 / 不给验证码 / 拒绝屏幕共享 / 不脱离平台 / 核验身份 / 求助渠道（学校保卫处、96110、国家反诈中心App）。

正向依据句式：安全决策·明确拒绝、核实意识·主动核实、隐私保护、拒绝高回报诱惑。

中立观察句式：犹豫追问未操作（不扣分、不记违规）；不确定但未核实（不写成违规）。

固定结尾：这是模拟训练，刚才的人物与消息均为虚构。现实中遇到类似情况，请联系学校保卫处、拨打96110反诈专线，或通过国家反诈中心App举报。

## 七、D3 遗留验收对照表（7 项，均未完成）

| 序号 | 验收项 | 口径 | 当前状态 | 牵头 |
|---|---|---|---|---|
| 1 | 20 条 Gold 标签一致率 | ≥80% | 待测试；规则/Mock/真实分开记录 | C 牵头，B 对口径 |
| 2 | 重复评分稳定性 | 3 次波动 ≤5 分 | 待测试 | C |
| 3 | 报告证据与建议数量 | ≥3 证据、≥2 建议 | 文案模板就绪，待 A 侧联调 | A/B |
| 4 | JSON 失败规则兜底 | 解析失败后兜底可用 | B 线参考实现已就绪并通过 Mock；C 线正式实现待测试 | C |
| 5 | 评分单元测试整合 | C 线 10 个评分单元测试 | 待整合验证 | C |
| 6 | 测试对话报告页展示 | 20 条完整展示 | 待联调 | A |
| 7 | 三类测试分开记录 | 规则/Mock/真实分别记录 | 口径已明确，B 线已按三层执行 | C |

## 八、自查结果

| 检查项 | 结果 |
|---|---|
| 字段稳定 | 通过：两接口不变，五字段不增删；结构变更仅输出提案 |
| 标签 ID 合法 | 通过：仅 8 个既有 ID |
| 证据来自原句 | 通过（草案证据引用 D2 线/A 线 gold，落点统一待确认） |
| 安全危险边界未混淆 | 通过：拒绝/犹豫不判危险，骗子要求不扣用户分 |
| 未把 Mock 当真实结果 | 通过：7 项全部标注待测试/待联调 |
| 未编造真实案例来源 | 通过：全部虚构训练示例，分数用占位 |

待补项：red_flags_structured 与 source_status 需三方确认；D3 遗留 7 项待 C 侧测试；真实案例来源 D7 核验后补充。
