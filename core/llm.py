"""core/llm.py —— LLM 适配层（openai 兼容接口）。

对外只暴露一个入口：chat(user_message, history=None)。
页面不需要关心 Key 从哪来、超时怎么办、报错怎么翻译成人话。

职责：
1. 从环境变量读取 LLM_API_KEY / LLM_BASE_URL / LLM_MODEL，密钥不写进代码。
2. 内部组装 messages：history（可为 None）+ 当前用户消息。
3. 统一超时（30s）、重试（2 次，间隔 1s）与异常（全部收敛为 LLMError）。
4. 支持 json_mode，供后续评分 / Judge 模块要求结构化输出。

安全约定：抛出的异常信息先脱敏，不会出现完整 API Key。
"""

from __future__ import annotations

import logging
import os
import re
import time
from typing import Any

from core.privacy import scrub
from openai import (
    APIConnectionError,
    APIError,
    APITimeoutError,
    AuthenticationError,
    NotFoundError,
    OpenAI,
    PermissionDeniedError,
)

__all__ = ["LLMError", "build_http_client", "build_openai_client", "chat"]

logger = logging.getLogger(__name__)

REQUEST_TIMEOUT = 30.0  # 单次请求超时（秒）
MAX_RETRIES = 2  # 失败后重试次数（总共最多 3 次请求）
RETRY_DELAY = 1.0  # 重试间隔（秒）
PROXY_ENV_VARS = ("LLM_PROXY", "HTTPS_PROXY", "https_proxy")

_KEY_PREFIX_RE = re.compile(r"sk-[A-Za-z0-9_\-]{8,}")
_ALLOWED_ROLES = ("user", "assistant")


class LLMError(Exception):
    """LLM 调用失败。message 面向使用者，可直接展示，且不含密钥。"""


def _redact(value: Any) -> str:
    """把异常/字符串转成脱敏文本：抹掉环境变量里的 Key 与 sk- 长串。"""
    text = str(value)
    key = os.getenv("LLM_API_KEY", "").strip()
    if key and key in text:
        text = text.replace(key, "***")
    return scrub(_KEY_PREFIX_RE.sub("sk-***", text))


def _load_config() -> tuple[str, str, str]:
    """读取三个必填环境变量；缺一个或多个时一次性列全，且不带任何密钥内容。"""
    hints = {
        "LLM_API_KEY": "你的 API Key",
        "LLM_BASE_URL": "OpenAI 兼容接口地址，例如 https://api.deepseek.com/v1",
        "LLM_MODEL": "模型名，例如 deepseek-chat、gpt-4o-mini",
    }
    missing = [
        f"  - {name}：{hint}"
        for name, hint in hints.items()
        if not os.getenv(name, "").strip()
    ]
    if missing:
        raise LLMError(
            "缺少环境变量：\n"
            + "\n".join(missing)
            + "\n请复制 .env.example 为 .env 后填写，或在部署平台（Streamlit Secrets）中配置"
        )
    return (
        os.getenv("LLM_API_KEY", "").strip(),
        os.getenv("LLM_BASE_URL", "").strip(),
        os.getenv("LLM_MODEL", "").strip(),
    )


def _proxy_url() -> str | None:
    """返回显式配置的代理地址；没配置就返回 None（直连）。"""
    for name in PROXY_ENV_VARS:
        value = os.getenv(name, "").strip()
        if value:
            return value
    return None


def build_http_client(timeout: float | None = None):
    """构造 HTTP 客户端。

    httpx 默认 trust_env=True，会把 Windows 系统代理（注册表里的 Clash 等）
    自动挂到所有请求上；代理一旦抖动，请求就变成 502，页面只显示
    「对方暂时没有回应」，很难排查。这里默认直连，只有显式配置
    LLM_PROXY / HTTPS_PROXY 时才走代理。
    """
    try:  # 该环境的 openai 依赖 httpx2
        import httpx2 as httpx
    except ImportError:  # 标准 openai 依赖 httpx
        import httpx

    return httpx.Client(
        proxy=_proxy_url(),
        trust_env=False,
        timeout=REQUEST_TIMEOUT if timeout is None else timeout,
    )


def build_openai_client(api_key: str, base_url: str, timeout: float | None = None) -> OpenAI:
    """创建 OpenAI 客户端：不继承系统代理，重试只由本模块控制。"""
    return OpenAI(
        api_key=api_key,
        base_url=base_url,
        timeout=REQUEST_TIMEOUT if timeout is None else timeout,
        max_retries=0,
        http_client=build_http_client(timeout),
    )


def _get_client(api_key: str, base_url: str) -> OpenAI:
    """按已校验的配置创建客户端。"""
    return build_openai_client(api_key, base_url)



def _build_messages(
    user_message: str,
    history: list[dict[str, str]] | None,
    system_prompt: str | None = None,
) -> list[dict[str, str]]:
    """组装 messages：系统提示词 + 历史消息 + 当前用户消息。"""
    if not isinstance(user_message, str) or not user_message.strip():
        raise LLMError("user_message 不能为空，请传入当前用户消息字符串")

    messages: list[dict[str, str]] = []

    if system_prompt is not None:
        if not isinstance(system_prompt, str) or not system_prompt.strip():
            raise LLMError("system_prompt 必须是非空字符串或 None")
        messages.append({
            "role": "system",
            "content": system_prompt
        })

    if history is not None:
        if not isinstance(history, list):
            raise LLMError("history 必须是消息列表或 None")
        for index, item in enumerate(history, start=1):
            if not isinstance(item, dict):
                raise LLMError(
                    f'history 第 {index} 条格式不正确，应为 {{"role": ..., "content": ...}}'
                )
            role = item.get("role")
            content = item.get("content")
            if role not in _ALLOWED_ROLES:
                raise LLMError(
                    f"history 第 {index} 条 role 不合法：只允许 user 或 assistant"
                )
            if not isinstance(content, str):
                raise LLMError(f"history 第 {index} 条 content 必须是字符串")
            messages.append({"role": role, "content": content})

    messages.append({"role": "user", "content": user_message})
    return messages

    """按约定组装 messages：history 在前，当前用户消息在最后。"""
    if not isinstance(user_message, str) or not user_message.strip():
        raise LLMError("user_message 不能为空，请传入当前用户消息字符串")

    messages: list[dict[str, str]] = []
    if history is not None:
        if not isinstance(history, list):
            raise LLMError("history 必须是消息列表或 None")
        for index, item in enumerate(history, start=1):
            if not isinstance(item, dict):
                raise LLMError(
                    f'history 第 {index} 条格式不正确，应为 {{"role": ..., "content": ...}}'
                )
            role = item.get("role")
            content = item.get("content")
            if role not in _ALLOWED_ROLES:
                raise LLMError(
                    f"history 第 {index} 条 role 不合法：只允许 user 或 assistant"
                )
            if not isinstance(content, str):
                raise LLMError(f"history 第 {index} 条 content 必须是字符串")
            messages.append({"role": role, "content": content})

    messages.append({"role": "user", "content": user_message})
    return messages


def chat(
    user_message: str,
    history: list[dict[str, str]] | None = None,
    temperature: float = 0.7,
    max_tokens: int = 800,
    json_mode: bool = False,
    system_prompt: str | None = None,
) -> str:
    """调用 chat.completions，返回 assistant 文本。

    参数：
        user_message: 当前用户消息字符串。
        history: 历史消息列表，格式 [{"role": "user"|"assistant", "content": "..."}]，允许为 None。
        temperature: 采样温度，默认 0.7。
        max_tokens: 最大生成 token，默认 800。
        json_mode: 为 True 时要求模型返回 JSON 对象字符串。

    异常：
        LLMError: 配置缺失、鉴权失败、超时/网络错误重试耗尽、返回为空等。
    """
    messages = _build_messages(user_message, history, system_prompt)
    api_key, base_url, model = _load_config()
    client = _get_client(api_key, base_url)

    request: dict[str, Any] = {
        "model": model,
        "messages": messages,
        "temperature": temperature,
        "max_tokens": max_tokens,
        "timeout": REQUEST_TIMEOUT,
    }
    if json_mode:
        request["response_format"] = {"type": "json_object"}

    last_error: Exception | None = None

    for attempt in range(1, MAX_RETRIES + 2):
        try:
            response = client.chat.completions.create(**request)
        except AuthenticationError as exc:
            # 鉴权失败重试没有意义，直接失败
            raise LLMError(f"API Key 无效或未授权：{_redact(exc)}") from exc
        except PermissionDeniedError as exc:
            raise LLMError(
                f"当前 API Key 无权访问该模型或接口：{_redact(exc)}"
            ) from exc
        except NotFoundError as exc:
            raise LLMError(
                f"模型或接口不存在，请检查 LLM_MODEL 与 LLM_BASE_URL：{_redact(exc)}"
            ) from exc
        except APITimeoutError as exc:
            last_error = exc
            logger.warning(
                "LLM 请求超时（第 %d/%d 次）", attempt, MAX_RETRIES + 1
            )
            if attempt <= MAX_RETRIES:
                time.sleep(RETRY_DELAY)
            continue
        except APIConnectionError as exc:
            last_error = exc
            logger.warning(
                "LLM 连接失败（第 %d/%d 次）：%s",
                attempt,
                MAX_RETRIES + 1,
                _redact(exc),
            )
            if attempt <= MAX_RETRIES:
                time.sleep(RETRY_DELAY)
            continue
        except APIError as exc:
            # 限流、5xx 等，记录后重试
            last_error = exc
            logger.warning(
                "LLM 请求失败（第 %d/%d 次）：%s: %s",
                attempt,
                MAX_RETRIES + 1,
                type(exc).__name__,
                _redact(exc),
            )
            if attempt <= MAX_RETRIES:
                time.sleep(RETRY_DELAY)
            continue

        choices = getattr(response, "choices", None)
        if not choices:
            raise LLMError("模型返回为空（choices 为空），请重试或检查模型是否可用")
        content = choices[0].message.content
        if not content or not str(content).strip():
            raise LLMError("模型返回了空内容，请重试或检查模型是否可用")
        return str(content)

    detail = _redact(last_error) if last_error is not None else "未知错误"
    hint = ""
    if last_error is not None and ("502" in detail or "503" in detail):
        hint = "（502/503 多为代理或网关异常：可先关掉/重启系统代理，或用 LLM_PROXY 指定一个可用代理）"
    raise LLMError(
        f"调用 LLM 失败（已重试 {MAX_RETRIES} 次，单次超时 {REQUEST_TIMEOUT:.0f}s）："
        f"{type(last_error).__name__ if last_error else 'UnknownError'}: {detail}{hint}"
    ) from last_error
