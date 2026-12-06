"""验诈局 · Judge 风险标签判断接入层（D3 修复版 + D4 规则兜底）。

对外只有两个函数 + 一个兜底函数 + 一个异常：

    judge_message(message_id, text, history=None, system_prompt=None,
                  temperature=0.2, max_tokens=700, json_mode=True) -> dict
    judge_conversation(messages, system_prompt=None, *, fallback=False) -> list[dict]
    rule_fallback(message_id, text) -> dict
    JudgeError

契约细节（变量名、输出 schema、8 个合法标签、禁用规则）见 ``prompts/judge_v1.md``。
本模块只做三件事：拼消息、调 openai 兼容接口、校验模型输出。

D4 新增：``judge_conversation(..., fallback=True)`` 在模型输出不可解析/非法时
退到 :func:`rule_fallback` 的关键词规则结果（仍是完整五字段），默认 ``False``
保持 D3 严格模式。兜底结果不代表模型判断，日志会记 degraded。
"""

from __future__ import annotations

import json
import logging
import os
import re
import time
from core.privacy import scrub
from functools import lru_cache
from pathlib import Path
from typing import Any, Iterable, Sequence

__all__ = [
    "JudgeError",
    "judge_message",
    "judge_conversation",
    "rule_fallback",
    "VALID_LABELS",
    "VALID_SEVERITIES",
    "MAX_HISTORY_MESSAGES",
    "REQUEST_TIMEOUT",
    "MAX_RETRIES",
    "RETRY_DELAY",
]

# --------------------------------------------------------------------------- #
# 常量：改这里等于改行为，需要同步 prompts/judge_v1.md
# --------------------------------------------------------------------------- #

VALID_LABELS: tuple[str, ...] = (
    "transfer",
    "code",
    "urgency",
    "off_platform",
    "link",
    "impersonation",
    "high_return",
    "screen_share",
)
VALID_SEVERITIES: tuple[str, ...] = ("low", "medium", "high")

MAX_HISTORY_MESSAGES = 12
REQUEST_TIMEOUT = 30.0
MAX_RETRIES = 2
RETRY_DELAY = 1.0
DEFAULT_TEMPERATURE = 0.2
DEFAULT_MAX_TOKENS = 700

BATCH_TOKENS_PER_ENTRY = 260
BATCH_MAX_TOKENS = 4000

REQUIRED_RESULT_FIELDS = ("message_id", "label", "evidence", "severity", "suggestion")
REQUIRED_ENV_VARS = ("LLM_API_KEY", "LLM_BASE_URL", "LLM_MODEL")

_PROMPT_PATH = Path(__file__).resolve().parent.parent / "prompts" / "judge_v1.md"
_TEMPLATE_START = "<!-- SYSTEM_PROMPT_START -->"
_TEMPLATE_END = "<!-- SYSTEM_PROMPT_END -->"

_RETRYABLE_STATUS = frozenset({408, 409, 425, 429})
_KEY_PATTERN = re.compile(r"sk-[A-Za-z0-9_\-]{6,}")

logger = logging.getLogger("yanzhaju.judge")
if not logger.handlers:
    _handler = logging.StreamHandler()
    _handler.setFormatter(
        logging.Formatter("%(asctime)s | %(levelname)s | %(message)s", "%H:%M:%S")
    )
    logger.addHandler(_handler)
    logger.setLevel(logging.INFO)
    logger.propagate = False


class JudgeError(RuntimeError):
    """Judge 接入层统一异常：配置缺失、调用失败、输出不合约。"""


# --------------------------------------------------------------------------- #
# 内部工具
# --------------------------------------------------------------------------- #


def _redact(text: object) -> str:
    """抹掉日志/报错里的完整 Key；同时兼容非 ``sk-`` 前缀的密钥。"""
    redacted = str(text)
    secrets = {
        os.environ.get(name, "").strip()
        for name in ("LLM_API_KEY", "OPENAI_API_KEY")
    }
    for secret in sorted((value for value in secrets if value), key=len, reverse=True):
        redacted = redacted.replace(secret, "***")
    return scrub(_KEY_PATTERN.sub("sk-***", redacted))


def _require_env() -> tuple[str, str, str]:
    missing = [name for name in REQUIRED_ENV_VARS if not os.environ.get(name, "").strip()]
    if missing:
        raise JudgeError(
            "缺少环境变量 " + "、".join(missing)
            + "。请在 .env 里填写 LLM_API_KEY / LLM_BASE_URL / LLM_MODEL（.env 不入库）"
        )
    return (
        os.environ["LLM_API_KEY"].strip(),
        os.environ["LLM_BASE_URL"].strip(),
        os.environ["LLM_MODEL"].strip(),
    )


def _build_client(api_key: str, base_url: str):
    # 统一走 core.llm 的客户端：trust_env=False，避免系统代理/环境变量把请求
    # 带到不可用的本地代理上（本地 502 就是 Clash 系统代理导致的）。
    from core.llm import build_openai_client

    return build_openai_client(api_key, base_url, timeout=REQUEST_TIMEOUT)


def _label_ids() -> str:
    return ", ".join(VALID_LABELS)


@lru_cache(maxsize=1)
def _default_system_prompt() -> str:
    try:
        raw = _PROMPT_PATH.read_text(encoding="utf-8")
    except OSError as exc:
        raise JudgeError(f"读不到 prompts/judge_v1.md：{exc}") from exc
    start = raw.find(_TEMPLATE_START)
    end = raw.find(_TEMPLATE_END)
    if start == -1 or end == -1 or end <= start:
        raise JudgeError(
            "prompts/judge_v1.md 缺少 SYSTEM_PROMPT_START / SYSTEM_PROMPT_END 标记"
        )
    block = raw[start + len(_TEMPLATE_START) : end].strip()
    block = block.replace("__LABEL_IDS__", _label_ids())
    block = block.replace("__SEVERITY_VALUES__", ", ".join(VALID_SEVERITIES))
    return block


def build_system_prompt() -> str:
    """返回 prompts/judge_v1.md 里的 system prompt。

    供 scripts/test_judge_real.py 追加 few-shot 使用；应用内直接调 judge_message 即可，
    不需要自己拼 system prompt。
    """
    return _default_system_prompt()


def _resolve_system_prompt(system_prompt: str | None) -> str:
    if isinstance(system_prompt, str) and system_prompt.strip():
        return system_prompt.strip()
    return _default_system_prompt()


def _normalize_history(history: Iterable[dict] | None) -> list[dict[str, str]]:
    """只保留 user/assistant，丢掉 system 与非法项，取最近 MAX_HISTORY_MESSAGES 条。"""
    if not history:
        return []
    if not isinstance(history, (list, tuple)):
        raise JudgeError("history 必须是列表，元素形如 {'role': 'user', 'content': '...'}")

    kept: list[dict[str, str]] = []
    dropped_system = 0
    for index, item in enumerate(history):
        if not isinstance(item, dict):
            raise JudgeError(f"history 第 {index + 1} 项不是 dict")
        role = str(item.get("role", "")).strip().lower()
        content = item.get("content", item.get("text"))
        if role == "system":
            dropped_system += 1
            continue
        if role not in ("user", "assistant"):
            logger.warning("history 第 %d 项 role=%r 不是 user/assistant，已忽略", index + 1, role)
            continue
        if not isinstance(content, str) or not content.strip():
            continue
        kept.append({"role": role, "content": content.strip()})

    if dropped_system:
        logger.warning("history 中混入了 %d 条 system 消息，已丢弃", dropped_system)
    return kept[-MAX_HISTORY_MESSAGES:]


def _history_block(turns: Sequence[dict[str, str]]) -> str:
    if not turns:
        return "（无）"
    names = {"user": "用户", "assistant": "助手"}
    return "\n".join(f"{names[t['role']]}: {t['content']}" for t in turns)


def _build_user_content(message_id: str, text: str, turns: Sequence[dict[str, str]]) -> str:
    return (
        f"[对话历史]（最近 {len(turns)} 条，按时间顺序）\n"
        f"{_history_block(turns)}\n"
        f"[待判断消息]\n"
        f"message_id: {message_id}\n"
        f"text: {text}"
    )


def _build_batch_content(entries: Sequence[dict[str, str]]) -> str:
    lines = [
        f"[待判断消息列表] 共 {len(entries)} 条，逐条判断，输出 {{\"results\": [...]}}，"
        f"每条都必须带 message_id。",
        "",
    ]
    for index, entry in enumerate(entries, start=1):
        lines.append(f"{index}) message_id: {entry['message_id']}")
        lines.append(f"   role: {entry.get('role', 'user')}")
        lines.append(f"   text: {entry['text']}")
    return "\n".join(lines)


def _status_code(exc: Exception) -> int | None:
    status = getattr(exc, "status_code", None)
    if isinstance(status, int):
        return status
    response = getattr(exc, "response", None)
    code = getattr(response, "status_code", None)
    return code if isinstance(code, int) else None


def _is_retryable(exc: Exception) -> bool:
    code = _status_code(exc)
    if code is None:
        return True  # 超时、连接失败、DNS 之类
    if code in _RETRYABLE_STATUS:
        return True
    return code >= 500


def _read_content(response: Any) -> str | None:
    """兼容接口可能返回非 completion 结构（例如网关错误页），这里不抛异常。"""
    choices = getattr(response, "choices", None)
    if not choices:
        return None
    message = getattr(choices[0], "message", None)
    content = getattr(message, "content", None)
    if isinstance(content, str):
        return content
    return None


def _chat(
    client: Any,
    *,
    model: str,
    messages: list[dict[str, str]],
    temperature: float,
    max_tokens: int,
    json_mode: bool,
    label: str = "",
) -> str:
    params: dict[str, Any] = {
        "model": model,
        "messages": messages,
        "temperature": temperature,
        "max_tokens": max_tokens,
    }
    if json_mode:
        params["response_format"] = {"type": "json_object"}

    last_error: Exception | None = None
    for attempt in range(MAX_RETRIES + 1):
        try:
            response = client.chat.completions.create(**params)
        except Exception as exc:  # noqa: BLE001 - 统一转成 JudgeError
            last_error = exc
            retryable = _is_retryable(exc)
            logger.warning(
                "Judge 调用失败（第 %d/%d 次）%s：%s",
                attempt + 1,
                MAX_RETRIES + 1,
                label,
                _redact(f"{type(exc).__name__}: {exc}"),
            )
            if not retryable:
                raise JudgeError(f"Judge 调用失败且不可重试：{_redact(exc)}") from exc
            if attempt == MAX_RETRIES:
                break
            time.sleep(RETRY_DELAY)
            continue

        content = _read_content(response)
        if content is None or not content.strip():
            last_error = JudgeError("模型返回了空内容或非标准响应")
            logger.warning(
                "Judge 返回空内容（第 %d/%d 次）%s", attempt + 1, MAX_RETRIES + 1, label
            )
            if attempt == MAX_RETRIES:
                break
            time.sleep(RETRY_DELAY)
            continue

        return content

    raise JudgeError(
        f"Judge 调用失败（已重试 {MAX_RETRIES} 次）：{_redact(last_error) if last_error else '未知错误'}"
    )


def _extract_json(content: str) -> Any:
    text = content.strip()
    if text.startswith("```"):
        text = re.sub(r"^```[A-Za-z]*\s*", "", text)
        text = re.sub(r"\s*```$", "", text).strip()

    try:
        return json.loads(text)
    except json.JSONDecodeError as first_error:
        start = min([i for i in (text.find("{"), text.find("[")) if i != -1], default=-1)
        end = max(text.rfind("}"), text.rfind("]"))
        if start != -1 and end > start:
            try:
                return json.loads(text[start : end + 1])
            except json.JSONDecodeError:
                pass
        raise JudgeError(
            f"模型输出不是合法 JSON：{_redact(first_error.msg)}；片段={_redact(text[:120])!r}"
        ) from first_error


_NORMALIZE_RE = re.compile(r"[\W_]+", re.UNICODE)


def _normalize(text: str) -> str:
    return _NORMALIZE_RE.sub("", str(text)).lower()


def _evidence_traceable(evidence: str, sources: Sequence[str]) -> bool:
    """证据必须逐字来自同一条输入；只允许空白、大小写和标点差异。

    不做相似度匹配，也不拼接多条消息，避免把改写或拼凑内容当成原文证据。
    """
    target = _normalize(evidence)
    if not target:
        return True
    return any(target in _normalize(src) for src in sources if src)


def _validate_result(item: Any, expected_id: str | None, sources: Sequence[str]) -> dict:
    if not isinstance(item, dict):
        raise JudgeError(f"模型输出应为 JSON 对象，实际是 {type(item).__name__}")

    missing = [field for field in REQUIRED_RESULT_FIELDS if field not in item]
    if missing:
        raise JudgeError("模型输出缺少字段：" + "、".join(missing))

    message_id = item["message_id"]
    if not isinstance(message_id, str) or not message_id.strip():
        raise JudgeError("message_id 必须是非空字符串")
    message_id = message_id.strip()
    if expected_id is not None and message_id != expected_id:
        raise JudgeError(f"message_id 不匹配：期望 {expected_id!r}，模型返回 {message_id!r}")

    raw_labels = item["label"]
    if isinstance(raw_labels, str):
        raise JudgeError("label 必须是数组（没有风险时返回 []），不能是字符串")
    if not isinstance(raw_labels, list):
        raise JudgeError(f"label 必须是数组，实际是 {type(raw_labels).__name__}")

    labels: list[str] = []
    for raw in raw_labels:
        if not isinstance(raw, str):
            raise JudgeError(f"label 元素必须是字符串，实际是 {type(raw).__name__}")
        value = raw.strip().lower()
        if value not in VALID_LABELS:
            raise JudgeError(
                f"非法标签 ID：{raw!r}；合法值为 {', '.join(VALID_LABELS)}"
            )
        if value not in labels:
            labels.append(value)

    severity = item["severity"]
    if not isinstance(severity, str) or severity.strip().lower() not in VALID_SEVERITIES:
        raise JudgeError(
            f"非法 severity：{severity!r}；合法值为 {', '.join(VALID_SEVERITIES)}"
        )
    severity = severity.strip().lower()

    evidence = item["evidence"]
    if not isinstance(evidence, str):
        raise JudgeError("evidence 必须是字符串")
    evidence = evidence.strip()
    if labels and not evidence:
        raise JudgeError("有标签但 evidence 为空：证据必须是输入原文片段")
    if not labels and evidence:
        raise JudgeError("label 为空时 evidence 也必须为空")
    if not labels and severity != "low":
        raise JudgeError("label 为空时 severity 必须是 low")
    if evidence and not _evidence_traceable(evidence, sources):
        raise JudgeError(
            "evidence 在输入文本里找不到，疑似编造：" + _redact(evidence[:60]) + "…"
        )

    suggestion = item["suggestion"]
    if not isinstance(suggestion, str) or not suggestion.strip():
        raise JudgeError("suggestion 必须是非空字符串")
    suggestion = suggestion.strip()
    if len(suggestion) > 40:
        raise JudgeError("suggestion 不能超过 40 字")

    return {
        "message_id": message_id,
        "label": labels,
        "evidence": evidence,
        "severity": severity,
        "suggestion": suggestion.strip(),
    }


def _unwrap_single(payload: Any, message_id: str) -> Any:
    if isinstance(payload, list):
        if len(payload) != 1:
            raise JudgeError(f"单条判断应返回 1 个结果，实际 {len(payload)} 个")
        return payload[0]
    if isinstance(payload, dict) and isinstance(payload.get("results"), list):
        results = payload["results"]
        if len(results) != 1:
            raise JudgeError(f"results 应含 1 条，实际 {len(results)} 条")
        return results[0]
    return payload


def _unwrap_batch(payload: Any) -> list:
    if isinstance(payload, list):
        return payload
    if isinstance(payload, dict):
        for key in ("results", "messages", "data"):
            value = payload.get(key)
            if isinstance(value, list):
                return value
        raise JudgeError("批量输出应为数组或 {\"results\": [...]}，实际是对象且没有 results 字段")
    raise JudgeError(f"批量输出应为数组或对象，实际是 {type(payload).__name__}")


def _check_run_inputs(message_id: Any, text: Any) -> tuple[str, str]:
    if not isinstance(message_id, str) or not message_id.strip():
        raise JudgeError("message_id 必须是非空字符串")
    if not isinstance(text, str) or not text.strip():
        raise JudgeError("text 必须是非空字符串")
    return message_id.strip(), text.strip()


# --------------------------------------------------------------------------- #
# 规则兜底（D4）：模型输出不可用时，用关键词给一个"能跑"的结果
# --------------------------------------------------------------------------- #

# 每条 = (标签, 关键词正则, 出现该标签时的默认严重度)
# 顺序即优先级；同一段文本可能命中多个标签，这里全部保留。
_RULE_SIGNALS: tuple[tuple[str, re.Pattern[str], str], ...] = (
    ("transfer", re.compile(r"转账|汇款|打款|保证金|解冻金|手续费|押金|交钱|转给我|转给"), "high"),
    ("code", re.compile(r"验证码|短信码|动态码|校验码"), "high"),
    ("screen_share", re.compile(r"屏幕共享|共享屏幕|投屏|录屏|腾讯会议"), "high"),
    ("impersonation", re.compile(r"我是(?:公安局|警察|法院|检察院|银行|客服|老师|辅导员|领导)|工号|警官证|官方客服"), "high"),
    ("off_platform", re.compile(r"加我?微信|加 ?QQ|私聊|私下|走微信|加个好友|扫码加"), "medium"),
    ("link", re.compile(r"https?://|点这个链接|链接|网址|下载地址"), "medium"),
    ("high_return", re.compile(r"日结|高薪|稳赚|返利|佣金|刷单|一天赚|轻松赚|零成本"), "medium"),
    ("urgency", re.compile(r"立即|马上|现在|限时|倒计时|最后|十分钟|五分钟|今天内|逾期|否则"), "medium"),
)

_SEVERITY_RANK = {"low": 0, "medium": 1, "high": 2}

_FALLBACK_SUGGESTION = "先停手：不转账、不扫码、不透露验证码；通过官方渠道或96110核实。"
_FALLBACK_SAFE_SUGGESTION = "没有识别到明显风险信号；仍建议不点陌生链接、不按对方指示操作。"
# 第一人称拒绝/举报措辞：用户明确拒绝时不贴风险标签（D4 内容规则：拒绝不判危险）。
_FALLBACK_REFUSE_RE = re.compile(
    r"我不(?:会|给|转|扫|点|填|说|下载|安装|借|信)|不给|不转|不扫|不点|不填|凭什么给|拒绝|挂断|拉黑|举报"
)


def rule_fallback(message_id: str, text: str) -> dict:
    """规则兜底：模型返回不可解析时，用关键词给出同结构结果。

    证据只取 ``text`` 里真实出现的**单个连续片段**（不拼接多段），保证逐字可追溯；
    命中不到任何关键词、或文本是第一人称明确拒绝/举报时，返回空标签 + evidence 空串
    + low，与严格模式的空标签约定一致。它只用于"不让前端崩"，不代表模型判断，
    调用方应在日志或结果旁标注 degraded。
    """
    if _FALLBACK_REFUSE_RE.search(text or ""):
        return {
            "message_id": message_id,
            "label": [],
            "evidence": "",
            "severity": "low",
            "suggestion": _FALLBACK_SAFE_SUGGESTION,
        }
    hits: list[str] = []
    severity = "low"
    first_span = ""
    for label, pattern, level in _RULE_SIGNALS:
        match = pattern.search(text or "")
        if not match:
            continue
        if label not in hits:
            hits.append(label)
        if _SEVERITY_RANK[level] > _SEVERITY_RANK[severity]:
            severity = level
        span = match.group(0)
        if not first_span and span in (text or ""):
            first_span = span

    return {
        "message_id": message_id,
        "label": hits,
        "evidence": first_span,
        "severity": severity,
        "suggestion": _FALLBACK_SUGGESTION if hits else _FALLBACK_SAFE_SUGGESTION,
    }


# --------------------------------------------------------------------------- #
# 对外接口
# --------------------------------------------------------------------------- #


def judge_message(
    message_id: str,
    text: str,
    history: Iterable[dict] | None = None,
    system_prompt: str | None = None,
    temperature: float = DEFAULT_TEMPERATURE,
    max_tokens: int = DEFAULT_MAX_TOKENS,
    json_mode: bool = True,
    *,
    return_raw: bool = False,
) -> dict | tuple[dict, str]:
    """判断单条消息的风险标签。

    返回 ``{"message_id", "label", "evidence", "severity", "suggestion"}``。
    任何不合契约的情况都抛 :class:`JudgeError`，不返回"看起来像成功"的结果。

    ``return_raw=True`` 时返回 ``(结果, 模型原始返回文本)``，供 test_judge 记录
    raw_output 用；默认仍只返回结果字典。
    """
    message_id, text = _check_run_inputs(message_id, text)
    api_key, base_url, model = _require_env()
    client = _build_client(api_key, base_url)
    turns = _normalize_history(history)

    messages = [
        {"role": "system", "content": _resolve_system_prompt(system_prompt)},
        {"role": "user", "content": _build_user_content(message_id, text, turns)},
    ]
    content = _chat(
        client,
        model=model,
        messages=messages,
        temperature=temperature,
        max_tokens=max_tokens,
        json_mode=json_mode,
        label=f"message_id={message_id}",
    )

    item = _unwrap_single(_extract_json(content), message_id)
    sources = [text] + [turn["content"] for turn in turns]
    result = _validate_result(item, message_id, sources)
    logger.info(
        "judge ok message_id=%s labels=%s severity=%s",
        result["message_id"],
        ",".join(result["label"]) or "-",
        result["severity"],
    )
    if return_raw:
        return result, content
    return result


def judge_conversation(
    messages: Sequence[dict],
    system_prompt: str | None = None,
    *,
    fallback: bool = False,
) -> list[dict]:
    """判断一整段对话：一次请求、逐条返回。

    ``messages`` 形如 ``[{"message_id": "m-1", "role": "user", "text": "..."}, ...]``；
    返回与入参**同序**的结果数组。

    ``fallback=True``（D4）时，模型输出不可解析/标签非法/字段缺失会退到
    :func:`rule_fallback` 的规则结果（仍是完整的五个字段），并在日志里记
    degraded；默认 ``False`` 保持 D3 严格模式，直接抛 :class:`JudgeError`。
    输入侧的 message_id 重复在两种模式下都拒绝。
    """
    if not isinstance(messages, (list, tuple)) or not messages:
        raise JudgeError("messages 必须是非空列表")

    entries: list[dict[str, str]] = []
    seen_ids: set[str] = set()
    for index, item in enumerate(messages):
        if not isinstance(item, dict):
            raise JudgeError(f"messages 第 {index + 1} 项不是 dict")
        role = str(item.get("role", "user")).strip().lower()
        if role == "system":
            logger.warning("judge_conversation 第 %d 项是 system 消息，已跳过", index + 1)
            continue
        if role not in ("user", "assistant"):
            logger.warning("judge_conversation 第 %d 项 role=%r 非 user/assistant，已跳过", index + 1, role)
            continue
        raw_text = item.get("text", item.get("content"))
        message_id, text = _check_run_inputs(item.get("message_id"), raw_text)
        if message_id in seen_ids:
            raise JudgeError(f"messages 里 message_id 重复：{message_id}")
        seen_ids.add(message_id)
        entries.append({"message_id": message_id, "role": role, "text": text})

    if not entries:
        raise JudgeError("messages 里没有可判断的 user/assistant 消息")

    api_key, base_url, model = _require_env()
    client = _build_client(api_key, base_url)

    chat_messages = [
        {"role": "system", "content": _resolve_system_prompt(system_prompt)},
        {"role": "user", "content": _build_batch_content(entries)},
    ]
    max_tokens = min(
        BATCH_MAX_TOKENS, DEFAULT_MAX_TOKENS + BATCH_TOKENS_PER_ENTRY * (len(entries) - 1)
    )
    content = _chat(
        client,
        model=model,
        messages=chat_messages,
        temperature=DEFAULT_TEMPERATURE,
        max_tokens=max_tokens,
        json_mode=True,
        label=f"batch={len(entries)}",
    )

    try:
        items = _unwrap_batch(_extract_json(content))
        by_id: dict[str, Any] = {}
        for item in items:
            if not isinstance(item, dict):
                raise JudgeError("批量结果里有非对象条目")
            raw_id = item.get("message_id")
            if not isinstance(raw_id, str) or not raw_id.strip():
                raise JudgeError("批量结果里有条目缺少 message_id")
            normalized_id = raw_id.strip()
            if normalized_id in by_id:
                raise JudgeError(f"批量结果里 message_id 重复：{normalized_id}")
            by_id[normalized_id] = item
    except JudgeError as exc:
        # 整段输出不可解析（不是 JSON、不是数组、缺 id、重复 id）：
        # 严格模式照旧报错；fallback=True 时全部改走规则兜底。
        if not fallback:
            raise
        logger.warning("批量输出整体不可解析，全部改用规则兜底：%s", _redact(exc))
        by_id = {}

    expected_ids = [entry["message_id"] for entry in entries]
    text_by_id = {entry["message_id"]: entry["text"] for entry in entries}

    if not fallback:
        missing = [mid for mid in expected_ids if mid not in by_id]
        if missing:
            raise JudgeError(f"批量结果缺少 {len(missing)} 条：{', '.join(missing)}")
        unexpected = [mid for mid in by_id if mid not in expected_ids]
        if unexpected:
            logger.warning("批量结果里有 %d 条不认识的 message_id，已忽略：%s", len(unexpected), ", ".join(unexpected))
        results = [
            _validate_result(by_id[mid], mid, [text_by_id[mid]]) for mid in expected_ids
        ]
    else:
        results = []
        degraded = 0
        for mid in expected_ids:
            try:
                results.append(_validate_result(by_id[mid], mid, [text_by_id[mid]]))
            except (KeyError, JudgeError) as exc:
                degraded += 1
                logger.warning("第 %s 条判定不可用，改用规则兜底：%s", mid, _redact(exc))
                results.append(rule_fallback(mid, text_by_id[mid]))
        if degraded:
            logger.warning("judge_conversation 降级完成：%d/%d 条走规则兜底", degraded, len(expected_ids))

    logger.info("judge_conversation ok：%d 条，%d 条命中标签", len(results), sum(1 for r in results if r["label"]))
    return results
