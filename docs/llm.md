# 验诈局 · LLM 适配层（D1-B）

给 Streamlit 页面提供**唯一**的大模型调用入口：`core/llm.py` 里的 `chat()`。
页面不用关心 Key 从哪来、超时怎么办、报错怎么翻译成人话。

D1 关卡对应关系：能发一条消息 → `scripts/test_llm.py` 打印 `reply=pong`；密钥不入库 → `.env` 已被 `.gitignore` 忽略。

## 环境检查

```powershell
python --version    # 需要 3.11+
git --version
```

## 安装

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

> 如果 PowerShell 禁止激活脚本，先执行 `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`；也可以不激活，直接用 `.\.venv\Scripts\python.exe -m pip install -r requirements.txt`。

## 配置

```powershell
Copy-Item .env.example .env
notepad .env
```

| 变量 | 说明 | 示例 |
|---|---|---|
| `LLM_API_KEY` | 你的 Key，只填在 `.env` | `sk-...` |
| `LLM_BASE_URL` | OpenAI 兼容接口地址，通常带 `/v1` | `https://api.deepseek.com/v1` |
| `LLM_MODEL` | 模型名 | `deepseek-chat` |

`.env` 不进 git、不进群、不进截图。线上部署改用 Streamlit Secrets（键名相同）。

## 自测

```powershell
python scripts\test_llm.py
```

> 没有激活虚拟环境时，用 `.\.venv\Scripts\python.exe scripts\test_llm.py`。

成功：

```
model=deepseek-chat
elapsed=1.23s
reply=pong
```

失败会打印 `elapsed=`、中文 `error=` 和最小修复步骤，退出码 1；不会甩 traceback，也不会泄露 Key。

## 代码结构

```
core/llm.py          LLMError + chat()，超时 30s、失败重试 2 次（间隔 1s）
scripts/test_llm.py  连通自测，读 .env 后发一条「回复pong」
```

## 给页面（A）的调用契约

```python
from core.llm import LLMError, chat

try:
    text = chat(
        "同学你好，我是平台售后……",      # 当前用户消息
        history=[                       # 历史消息，没有就传 None
            {"role": "user", "content": "……"},
            {"role": "assistant", "content": "……"},
        ],
        temperature=0.7,
        max_tokens=800,
        json_mode=False,                # 需要结构化输出时置 True
    )
except LLMError as exc:
    st.error(str(exc))                  # exc 已经是给人看的中文，可直接显示
```

`chat()` 只抛 `LLMError` 一种异常，页面 `except LLMError` 即可兜底。

**接口提醒**：D1 交付要求为 `chat(user_message, history=None)`，与计划书里早期写的 `chat(messages, ...)` 不同；A 集成时请按上面的写法调用。当前接口不含 `system_prompt` 参数，骗子 Prompt 的注入方式需在联调时确认（建议把 Prompt 作为首条 user 消息前缀，或由 B 在 D2 提接口变更新增 `system_prompt`）。

## 验证记录

本地 mock（代码路径验证，非真实 API）：

| 场景 | 结果 |
|---|---|
| 正常调用 | `model` / `elapsed` / `reply=pong` 正确输出 |
| 401 鉴权失败 | 报「API Key 无效或未授权」，Key 已脱敏为 `***` |
| 端点不可达 | 重试 2 次后报「调用 LLM 失败」，退出码 1 |
| 缺环境变量 | 立刻报「缺少环境变量 …」，不发请求 |
| `json_mode=True` | 请求体 `response_format={"type":"json_object"}` |
| 历史消息 | `messages` 按 history + 当前消息顺序组装 |

真实调用（2026-12-01，DeepSeek `deepseek-chat`，测试消息「回复pong」）：

```
model=deepseek-chat
elapsed=0.84s
reply=Pong! 🏓
```

> mock 只验证代码路径，不能替代真实调用；上面的真实结果已同步到 PR 第 4 节。
