# 验诈局 · LLM 适配层（B · D2 版）

给 Streamlit 页面提供**唯一**的大模型调用入口：`core/llm.py` 的 `chat()`。
页面不用关心 Key 从哪来、历史多长、超时怎么办、报错怎么翻译成人话。

## 环境要求

- Windows + PowerShell
- Python 3.11 以上（命令用 `python`，不要用 `python3`；装包用 `python -m pip`）

## 安装

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

## 配置

```powershell
Copy-Item .env.example .env
notepad .env
```

| 变量 | 说明 | 示例 |
|---|---|---|
| `LLM_API_KEY` | 你的 Key，只填在 `.env` | `sk-xxxxxxxx` |
| `LLM_BASE_URL` | OpenAI 兼容接口地址，带 `/v1` | `https://api.deepseek.com/v1` |
| `LLM_MODEL` | 模型名 | `deepseek-chat` |

`.env` 不进 git、不进群、不进截图。线上部署改用 Streamlit Secrets（键名相同）。

## 自测：6 条对话线

```powershell
.\.venv\Scripts\python.exe scripts\test_llm.py
```

每条线跑 1 局，打印 `model` / `line` / `elapsed` / `reply` / `expected_signals`
（`expected_signals` 是场景预期信号，不是 Judge 判定），最后汇总 P95，
并把完整记录写进 `docs/test_record.json`（失败也如实记录，不伪造成功）。

## 接口（v2）

```python
from core.llm import LLMError, chat

try:
    text = chat(
        user_message=prompt,          # 当前用户消息（非空字符串）
        history=messages,             # [{"role": "user"|"assistant", "content": "..."}]，可为 None
        system_prompt=persona,        # 可选，存在时放 messages 最前面
        temperature=0.7,
        max_tokens=700,               # v2 默认 700（v1 是 800）
        json_mode=False,              # True 时要求返回 JSON 对象
    )
except LLMError as exc:
    st.error(str(exc))                # 已经是中文，可以直接显示
```

规则：

| 项 | 值 |
|---|---|
| 历史消息 | 只保留最近 **12** 条，超出截断最早的；role 统一小写，content 不改写 |
| 超时 | 单次 **30s** |
| 重试 | 失败重试 **2 次**，间隔 1s（总计最多 3 次请求） |
| 鉴权失败 | 不重试，直接抛 `LLMError("API Key 无效或未授权…")` |
| 请求参数 400 | 不重试，直接抛 `LLMError("请求被服务端拒绝（400）…")` |
| 其他失败 | 超时/连接/5xx/429 记录 `last_error`，重试结束后按类型给出 fallback 说明再抛 `LLMError` |
| 返回值 | 模型回复文本（非空） |
| 安全性 | 异常与日志里的 Key 一律脱敏成 `***` |

### 从 v1 升级

D1 的签名是 `chat(user_message, history=None, temperature=0.7, max_tokens=800, json_mode=False)`；
v2 新增 `system_prompt`，`max_tokens` 默认值 800 → 700，历史只保留最近 12 条。
旧写法改成：

```python
# D1
chat(text, history=messages)
# D2
chat(text, history=messages, system_prompt=persona)
```

## 目录

```
core/llm.py            LLM 适配层（v2）
scripts/test_llm.py    6 条对话线测试 + 记录 + P95
prompts/scammer_v1.md  人设 Prompt 的版本与变量契约（不含话术正文）
data/scenarios.schema.json  场景字段结构说明（不含场景内容；实际场景数据 D3 再填 data/scenarios.json）
docs/test_record.json  最近一次测试记录（脚本生成）
```

## 常见错误

| 报错 | 原因 / 处理 |
|---|---|
| 缺少环境变量 LLM_API_KEY | 没建 `.env`，或变量名拼错 |
| API Key 无效或未授权 | Key 错/过期，或 `LLM_BASE_URL` 指错了服务商 |
| 模型或接口不存在 | `LLM_MODEL` 名字不对，或 `LLM_BASE_URL` 少了 `/v1` |
| 调用 LLM 超时 | 网络或代理问题，换更快的 `LLM_BASE_URL` |
| 连接不上 LLM 服务 | 域名不通、要挂代理，或 Base URL 写错 |
| 调用 LLM 触发限流（429） | 请求太密或额度用尽 |
