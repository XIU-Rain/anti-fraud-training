"""core/llm.py —— 验诈局 LLM 适配层 v2（D2）。

对外只有一个函数：``chat(user_message, history=None, system_prompt=None, ...)``
页面（Streamlit）不用关心 Key、超时、重试、截断和错误翻译。

本文件负责 6 件事：
1. 从环境变量读 LLM_API_KEY / LLM_BASE_URL / LLM_MODEL，缺了抛 LLMError。
2. 组装 messages：system_prompt → 最近 12 条历史 → 当前用户消息。
3. 历史消息超过 12 条时截断最早的，只保留最近 12 条，不改 role/content 结构。
4. 调用 openai 兼容接口：单次超时 30s，失败重试 2 次（间隔 1s）。
5. 失败时按错误类型给出 fallback 说明，统一抛 LLMError。
6. 日志与异常文本里抹掉 API Key。

安全约定：任何抛出的异常文本都已脱敏，不会出现完整 Key。
"""

from __future__ import annotations

import logging
import os
import re
import time
from collections.abc import Mapping, Sequence
from typing import Any

from openai import (
    APIConnectionError,
    APIError,
    APITimeoutError,
    AuthenticationError,
    BadRequestError,
    NotFoundError,
    OpenAI,
    PermissionDeniedError,
    RateLimitError,
)

__all__ = ["LLMError", "chat", "MAX_HISTORY_MESSAGES"]

logger = logging.getLogger(__name__)

# ---- 调用参数（D2 规格，改动请同步 PR 描述与 README）----
REQUEST_TIMEOUT = 30.0        # 单次请求超时（秒）
MAX_RETRIES = 2               # 失败后重试次数：总共最多 3 次请求
RETRY_DELAY = 1.0             # 重试间隔（秒）
MAX_HISTORY_MESSAGES = 12     # 历史消息最多带 12 条
DEFAULT_MAX_TOKENS = 700      # D2 起默认 700（D1 是 800）
ALLOWED_HISTORY_ROLES = ("user", "assistant")

_REQUIRED_ENV = ("LLM_API_KEY", "LLM_BASE_URL", "LLM_MODEL")
_ENV_HINTS = {
    "LLM_API_KEY": "你的 API Key（只填在 .env，不要提交）",
    "LLM_BASE_URL": "OpenAI 兼容接口地址，通常以 /v1 结尾",
    "LLM_MODEL": "模型名，例如 deepseek-chat、gpt-4o-mini",
}
_KEY_PREFIX_RE = re.compile(r"sk-[A-Za-z0-9_\-]{8,}")


class LLMError(Exception):
    """LLM 调用失败。

    message 面向使用者，可以直接展示到页面：已经是中文说明，且不含 Key。
    """


# --------------------------------------------------------------------------
# 内部工具
# --------------------------------------------------------------------------
def _redact(value: Any) -> str:
    """把异常/字符串转成脱敏文本：抹掉环境变量里的 Key 与所有 sk- 长串。"""
    text = str(value)
    key = os.getenv("LLM_API_KEY", "").strip()
    if key and key in text:
        text = text.replace(key, "***")
    return _KEY_PREFIX_RE.sub("sk-***", text)


def _require_env() -> tuple[str, str, str]:
    """一次性读出三项配置；缺哪项就全列出来，抛 LLMError。"""
    values = {name: os.getenv(name, "").strip() for name in _REQUIRED_ENV}
    missing = [name for name, value in values.items() if not value]
    if missing:
        detail = "；".join(f"{name}={_ENV_HINTS[name]}" for name in missing)
        raise LLMError(
            "缺少环境变量 " + "、".join(missing) + "。请复制 .env.example 为 .env 后填写（"
            + detail
            + "），或在 PowerShell 里设置 $env:LLM_API_KEY 等同名变量。"
        )
    return values["LLM_API_KEY"], values["LLM_BASE_URL"], values["LLM_MODEL"]


def _get_client(api_key: str, base_url: str) -> OpenAI:
    """按已校验的配置创建客户端。

    max_retries=0：重试只由本模块控制，避免和 SDK 内部重试叠加成 9 次。
    """
    return OpenAI(
        api_key=api_key,
        base_url=base_url,
        timeout=REQUEST_TIMEOUT,
        max_retries=0,
    )


def _response_format(json_mode: bool) -> dict[str, str] | None:
    """仅 JSON 模式传 response_format；text 模式交给服务端默认值。

    D1 已验证：部分 OpenAI 兼容服务会对 {"type": "text"} 返回 400，
    因此非 JSON 模式不显式传该字段。
    """
    return {"type": "json_object"} if json_mode else None


def _truncate_history(history: Sequence[Mapping[str, Any]] | None) -> list[dict[str, str]]:
    """规整历史消息：跳过非法项，只保留最近 MAX_HISTORY_MESSAGES 条。

    只保留 role/content 两个字段，不改写内容，也不合并相邻消息。
    """
    if not history:
        return []

    cleaned: list[dict[str, str]] = []
    skipped = 0
    for item in history:
        if not isinstance(item, Mapping):
            skipped += 1
            continue
        role = str(item.get("role", "")).strip().lower()
        content = item.get("content")
        if role not in ALLOWED_HISTORY_ROLES or not isinstance(content, str) or not content.strip():
            skipped += 1
            continue
        cleaned.append({"role": role, "content": content})

    if skipped:
        logger.warning("历史消息中有 %d 条格式不合法，已跳过", skipped)

    if len(cleaned) > MAX_HISTORY_MESSAGES:
        dropped = len(cleaned) - MAX_HISTORY_MESSAGES
        cleaned = cleaned[-MAX_HISTORY_MESSAGES:]
        logger.info("历史 %d 条，截断最早 %d 条，保留最近 %d 条", dropped + MAX_HISTORY_MESSAGES, dropped, MAX_HISTORY_MESSAGES)
    return cleaned


def _build_messages(
    user_message: str,
    history: Sequence[Mapping[str, Any]] | None,
    system_prompt: str | None,
) -> list[dict[str, str]]:
    """拼出最终 messages：system → 历史（≤12）→ 当前用户消息。"""
    if not isinstance(user_message, str) or not user_message.strip():
        raise LLMError("user_message 必须是非空字符串，当前收到的是：" + type(user_message).__name__)

    messages: list[dict[str, str]] = []
    if system_prompt is not None:
        if not isinstance(system_prompt, str) or not system_prompt.strip():
            raise LLMError("system_prompt 一旦传入就必须是非空字符串，收到空内容无法组装对话")
        messages.append({"role": "system", "content": system_prompt})

    messages.extend(_truncate_history(history))
    messages.append({"role": "user", "content": user_message})
    return messages


def _read_content(response: Any) -> str | None:
    """从 SDK 响应里取正文，取不到返回 None。

    为什么不能直接 ``response.choices[0].message.content``：网关/代理/校园网
    认证页有时会返回 200 的 HTML，SDK 解析失败时会把**原始字符串**当成返回值，
    直接取属性会抛 AttributeError 把整个对局崩掉。这里统一降级成「本轮失败」。
    """
    choices = getattr(response, "choices", None)
    if not isinstance(choices, (list, tuple)) or not choices:
        return None
    message = getattr(choices[0], "message", None)
    content = getattr(message, "content", None)
    if isinstance(content, str) and content.strip():
        return content
    return None


def _status_code(exc: BaseException) -> int | None:
    code = getattr(exc, "status_code", None)
    return code if isinstance(code, int) else None


def _fallback_message(exc: BaseException, attempts: int) -> str:
    """按错误类型给出可执行的 fallback 说明（D2 规格第 8 条）。"""
    kind = type(exc).__name__
    detail = _redact(exc)
    tail = f"（已尝试 {attempts} 次 = 首次 + 重试 {MAX_RETRIES} 次，单次超时 {REQUEST_TIMEOUT:.0f}s）：{kind}: {detail}"

    if isinstance(exc, APITimeoutError):
        return "调用 LLM 超时" + tail + "。建议：确认网络/代理，或换用响应更快的 LLM_BASE_URL。"
    if isinstance(exc, RateLimitError) or _status_code(exc) == 429:
        return "调用 LLM 触发限流（429）" + tail + "。建议：降低发请求频率，或更换有额度的 API Key。"
    if isinstance(exc, APIConnectionError):
        return "连接不上 LLM 服务" + tail + "。建议：检查 LLM_BASE_URL 是否含 /v1、域名能否 ping 通、是否要走代理。"
    code = _status_code(exc)
    if code is not None and code >= 500:
        return f"LLM 服务端错误（HTTP {code}）" + tail + "。建议：等待几分钟后重试，或换用备用模型。"
    return "调用 LLM 失败" + tail + "。建议：把 error= 这行发到项目群，附上耗时与模型名。"


# --------------------------------------------------------------------------
# 对外接口
# --------------------------------------------------------------------------
def chat(
    user_message: str,
    history: Sequence[Mapping[str, Any]] | None = None,
    system_prompt: str | None = None,
    temperature: float = 0.7,
    max_tokens: int = DEFAULT_MAX_TOKENS,
    json_mode: bool = False,
) -> str:
    """发一轮对话，返回模型回复文本。

    Args:
        user_message: 当前用户消息（非空字符串）。
        history: 历史消息 ``[{"role": "user"|"assistant", "content": "..."}]``，可为 None；
                 超过 12 条时只保留最近 12 条。
        system_prompt: 可选系统提示词，存在时放在 messages 最前面。
        temperature: 采样温度，默认 0.7。
        max_tokens: 回复上限，默认 700。
        json_mode: True 时要求模型输出 JSON 对象（response_format=json_object）。

    Returns:
        模型回复文本（非空）。

    Raises:
        LLMError: 缺少配置、鉴权失败、超时、连接失败、服务端错误或返回空内容。
    """
    messages = _build_messages(user_message, history, system_prompt)
    api_key, base_url, model = _require_env()
    client = _get_client(api_key, base_url)
    response_format = _response_format(json_mode)
    last_error: BaseException | None = None
    attempts = 0

    for attempt in range(1, MAX_RETRIES + 2):  # 1..3
        attempts = attempt
        try:
            request_kwargs = {
                "model": model,
                "messages": messages,
                "temperature": temperature,
                "max_tokens": max_tokens,
                "timeout": REQUEST_TIMEOUT,
            }
            if response_format is not None:
                request_kwargs["response_format"] = response_format
            response = client.chat.completions.create(**request_kwargs)
        except AuthenticationError as exc:
            # 鉴权失败重试没有意义，直接失败
            raise LLMError(f"API Key 无效或未授权：{_redact(exc)}") from exc
        except PermissionDeniedError as exc:
            raise LLMError(f"当前 API Key 无权访问该模型或接口：{_redact(exc)}") from exc
        except NotFoundError as exc:
            raise LLMError(
                f"模型或接口不存在，请检查 LLM_MODEL 与 LLM_BASE_URL：{_redact(exc)}"
            ) from exc
        except BadRequestError as exc:
            # 400 多为参数/配置问题，重试通常无意义，直接失败
            raise LLMError(f"请求被服务端拒绝（400）：{_redact(exc)}") from exc
        except APIError as exc:
            # 超时 / 连接失败 / 限流 / 5xx：记录 last_error 后重试
            last_error = exc
            logger.warning(
                "LLM 调用失败（第 %d/%d 次）：%s: %s",
                attempt,
                MAX_RETRIES + 1,
                type(exc).__name__,
                _redact(exc),
            )
            if attempt <= MAX_RETRIES:
                time.sleep(RETRY_DELAY)
            continue

        content = _read_content(response)
        if content is None or not content.strip():
            # 空回复 / 非标准响应都当成一次失败，重试后仍不行则抛出
            last_error = LLMError(
                "模型返回了空内容或非标准响应（可能是被安全策略拦截、模型不可用，"
                "或 LLM_BASE_URL 被网关/代理返回了网页）"
            )
            logger.warning("LLM 返回空内容（第 %d/%d 次）", attempt, MAX_RETRIES + 1)
            if attempt <= MAX_RETRIES:
                time.sleep(RETRY_DELAY)
            continue

        logger.debug(
            "LLM 调用成功：model=%s attempt=%d chars=%d", model, attempt, len(content)
        )
        return content

    if isinstance(last_error, LLMError):
        raise last_error
    raise LLMError(_fallback_message(last_error, attempts)) from last_error
