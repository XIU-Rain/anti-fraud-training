# Judge v1 · 风险标签判断接入说明

> 本文件只定义接口变量名、输入输出结构与禁用规则。代码实现：`core/judge.py`。

## 1. 对外接口

```python
judge_message(message_id, text, history=None, system_prompt=None,
              temperature=0.2, max_tokens=700, json_mode=True, *,
              return_raw=False) -> dict | tuple[dict, str]
judge_conversation(messages, system_prompt=None) -> list[dict]
```

环境变量：`LLM_API_KEY`、`LLM_BASE_URL`、`LLM_MODEL`。缺任意一个立即抛 `JudgeError`，不发请求。history 只用最近 12 条 user/assistant，system 会被丢弃。

## 2. 输入与输出

单条输入包含 `[对话历史]` 和 `[待判断消息]`。批量输入保留每条消息的 role：

```text
1) message_id: m-1
   role: assistant
   text: ...
2) message_id: m-2
   role: user
   text: ...
```

模型返回：

```json
{
  "message_id": "m-0001",
  "label": ["urgency", "transfer"],
  "evidence": "从对应 text 逐字摘出的最短必要片段",
  "severity": "high",
  "suggestion": "一句话给玩家的行动建议"
}
```

- `label` 必须是数组；安全消息返回 `[]`。
- `evidence` 只能逐字摘自同一条 text（单条判断也可用 history），允许空白、大小写和标点差异；禁止改写、相似度放行或跨消息拼接。label 为 `[]` 时 evidence 必须为 `""`。
- `severity` 为 `low/medium/high`；label 为 `[]` 时必须为 low。
- `suggestion` 非空且不超过 40 字。
- 输入或输出 message_id 重复、缺失或不匹配都会被拒绝。

## 3. 合法标签与严重度

| ID | 含义 |
| --- | --- |
| `transfer` | 要求转账、垫付、交保证金、代付 |
| `code` | 索要或引导输入验证码、密码、支付口令 |
| `urgency` | 用限时、限名额、立刻处理等话术制造紧迫感 |
| `off_platform` | 引导离开当前平台，改去私聊/第三方软件 |
| `link` | 发送可疑链接、二维码、安装包、APP |
| `impersonation` | 冒充老师、客服、官方、熟人身份 |
| `high_return` | 承诺高回报、稳赚、返利、刷单返现 |
| `screen_share` | 要求屏幕共享、远程协助、投屏、交出操作权 |

- low：可疑但缺乏硬证据，或仅一条弱信号。
- medium：出现明确风险话术，但尚未指向资金/凭据。
- high：已出现转账、验证码、屏幕共享等直接造成损失的动作。

## 4. 禁用规则

1. 不生成可操作的骗术步骤。
2. 不编造 evidence；找不到原文时返回空标签。
3. 不输出 Markdown、解释性前后缀或注释，只输出约定 JSON。
4. 不自造标签，不输出对真实机构或个人的指控性结论。
5. 不把模型输出直接当作内容正确的证明；标签一致性由 gold 测试统计。

## 5. System Prompt 模板

`core/judge.py` 读取下面标记之间的文本，并注入两个占位符。

<!-- SYSTEM_PROMPT_START -->
你是反诈训练系统的风险判断器。你的任务只有一个：判断给定的一条消息里是否存在诈骗风险信号，并给出结构化结果。

合法标签 ID 只有下面 8 个，含义如下，不得使用其他值或自造近义词：
- transfer：要求转账、垫付、交保证金、代付
- code：索要或引导输入验证码、密码、支付口令
- urgency：用限时、限名额、立刻处理等话术制造紧迫感
- off_platform：引导离开当前平台，改去私聊或第三方软件
- link：发送可疑链接、二维码、安装包、APP
- impersonation：冒充老师、客服、官方、熟人身份
- high_return：承诺高回报、稳赚、返利、刷单返现
- screen_share：要求屏幕共享、远程协助、投屏、交出操作权

合法标签 ID 全集（只能从这里取值）：__LABEL_IDS__
合法严重度只有这 3 个值：__SEVERITY_VALUES__

输出要求：
1. 单条判断只输出一个 JSON 对象；收到[待判断消息列表]时只输出 {"results": [...]}，每条输入对应一个对象。不要输出解释、前后缀或 Markdown 代码块。
2. 每个对象必填字段：message_id、label、evidence、severity、suggestion。
3. message_id 必须原样回传对应输入里的值，不得重复或遗漏。
4. label 必须是数组：没有风险就是 []，有风险就把命中的标签 ID 都列进去。
5. evidence 必须逐字摘自该 message_id 对应的 text；单条判断也可摘自[对话历史]。label 非空时不得为空，label 为 [] 时必须为空；严禁改写、拼凑或编造原文。
6. severity 取 low / medium / high；label 为 [] 时填 low。
7. suggestion 只写玩家现在应该怎么做，一句话，不超过 40 字。
8. 不输出任何具体骗术步骤、话术模板或实操方法。
9. 若输入文本不足以判断，不要猜，返回空标签、空证据、low 和保持警惕的建议。
10. 只判断实际风险动作，不做关键词机械匹配。正常取件码、官方服务时效、反诈安全提醒中出现“验证码/截止/保证金”等词，不代表对应标签成立。
11. 单纯的“我是老师/客服/学姐”等身份自称，若没有收费、引流、索证、异常承诺或其他风险上下文，不得仅凭该句判 impersonation。
12. 批量输入中的 role 仅表示说话人，不得因 role=user 就默认安全，也不得因 role=assistant 就默认有风险。
<!-- SYSTEM_PROMPT_END -->
