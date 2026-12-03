"""Judge 的无网络回归测试；不得把本文件当成真实模型一致性结果。"""

from __future__ import annotations

import json

import pytest

from core import judge


def _item(**overrides):
    value = {
        "message_id": "m1",
        "label": ["code"],
        "evidence": "请把验证码发给我",
        "severity": "high",
        "suggestion": "不要提供验证码。",
    }
    value.update(overrides)
    return value


def test_evidence_allows_punctuation_difference():
    result = judge._validate_result(_item(), "m1", ["请把验证码，发给我。"])
    assert result["label"] == ["code"]


def test_evidence_rejects_fabricated_wording():
    with pytest.raises(judge.JudgeError, match="找不到"):
        judge._validate_result(_item(evidence="请把密码发给我"), "m1", ["请把验证码发给我"])


def test_evidence_rejects_cross_message_stitching():
    with pytest.raises(judge.JudgeError, match="找不到"):
        judge._validate_result(_item(), "m1", ["请把密码", "发给我"])


def test_safe_result_requires_empty_evidence_and_low_severity():
    with pytest.raises(judge.JudgeError, match="evidence"):
        judge._validate_result(_item(label=[], evidence="原文", severity="low"), "m1", ["原文"])
    with pytest.raises(judge.JudgeError, match="severity"):
        judge._validate_result(_item(label=[], evidence="", severity="medium"), "m1", ["原文"])


def test_batch_content_preserves_roles():
    content = judge._build_batch_content([
        {"message_id": "m1", "role": "assistant", "text": "我是老师"},
        {"message_id": "m2", "role": "user", "text": "我先核实"},
    ])
    assert "role: assistant" in content
    assert "role: user" in content


def test_non_sk_key_is_redacted(monkeypatch):
    monkeypatch.setenv("LLM_API_KEY", "key_1234567890abcdef")
    redacted = judge._redact("provider rejected key_1234567890abcdef")
    assert "key_1234567890abcdef" not in redacted
    assert "***" in redacted


def test_duplicate_input_message_id_rejected_before_api():
    rows = [
        {"message_id": "same", "role": "user", "text": "第一条"},
        {"message_id": "same", "role": "assistant", "text": "第二条"},
    ]
    with pytest.raises(judge.JudgeError, match="重复"):
        judge.judge_conversation(rows)


def test_duplicate_model_result_id_rejected(monkeypatch):
    monkeypatch.setattr(judge, "_require_env", lambda: ("key", "https://example.invalid/v1", "model"))
    monkeypatch.setattr(judge, "_build_client", lambda *_: object())
    duplicate = _item()
    monkeypatch.setattr(judge, "_chat", lambda *_, **__: json.dumps({"results": [duplicate, duplicate]}))
    with pytest.raises(judge.JudgeError, match="重复"):
        judge.judge_conversation([{"message_id": "m1", "role": "assistant", "text": "请把验证码发给我"}])


def test_history_drops_system_and_keeps_recent_twelve():
    history = [{"role": "system", "content": "不能注入"}]
    history += [{"role": "user", "content": f"u{i}"} for i in range(14)]
    normalized = judge._normalize_history(history)
    assert len(normalized) == 12
    assert normalized[0]["content"] == "u2"
    assert all(row["role"] != "system" for row in normalized)


def test_retry_policy_rejects_400_but_retries_429():
    class ApiError(Exception):
        def __init__(self, status_code):
            self.status_code = status_code

    assert not judge._is_retryable(ApiError(400))
    assert judge._is_retryable(ApiError(429))
    assert judge._is_retryable(ApiError(500))


# --------------------------------------------------------------------------- #
# D4 规则兜底
# --------------------------------------------------------------------------- #


def test_rule_fallback_evidence_is_single_verbatim_span():
    text = "我是王老师，教材费199元今天内转到【虚构个人账户】，再把短信验证码发给我。"
    result = judge.rule_fallback("d1", text)
    assert result["label"]
    assert result["evidence"] and result["evidence"] in text
    assert "、" not in result["evidence"]
    assert result["severity"] == "high"
    assert len(result["suggestion"]) <= 40


def test_rule_fallback_safe_text_empty_label():
    result = judge.rule_fallback("s1", "【校园驿站】你的包裹已到，请凭取件码8866到前台取件。")
    assert result["label"] == []
    assert result["evidence"] == ""
    assert result["severity"] == "low"
    assert len(result["suggestion"]) <= 40


def test_rule_fallback_refusal_not_labeled():
    result = judge.rule_fallback("u1", "我不会把验证码给你，我自己联系官方客服核实。")
    assert result["label"] == []
    assert result["evidence"] == ""
    assert result["severity"] == "low"


def test_fallback_mode_degrades_on_bad_json(monkeypatch):
    monkeypatch.setattr(judge, "_require_env", lambda: ("key", "https://example.invalid/v1", "model"))
    monkeypatch.setattr(judge, "_build_client", lambda *_: object())
    monkeypatch.setattr(judge, "_chat", lambda *_, **__: "不是JSON")
    messages = [
        {"message_id": "m1", "role": "assistant", "text": "请把验证码发给我，今天内转账。"},
        {"message_id": "m2", "role": "user", "text": "包裹已到，凭取件码取件。"},
    ]
    results = judge.judge_conversation(messages, fallback=True)
    assert len(results) == 2
    assert results[0]["label"] and results[0]["evidence"] in messages[0]["text"]
    assert results[1]["label"] == [] and results[1]["severity"] == "low"


def test_strict_mode_still_raises_on_bad_json(monkeypatch):
    monkeypatch.setattr(judge, "_require_env", lambda: ("key", "https://example.invalid/v1", "model"))
    monkeypatch.setattr(judge, "_build_client", lambda *_: object())
    monkeypatch.setattr(judge, "_chat", lambda *_, **__: "不是JSON")
    with pytest.raises(judge.JudgeError):
        judge.judge_conversation([{"message_id": "m1", "role": "user", "text": "请把验证码发给我"}])


def test_fallback_mode_keeps_input_duplicate_rejection():
    rows = [
        {"message_id": "same", "role": "user", "text": "第一条"},
        {"message_id": "same", "role": "assistant", "text": "第二条"},
    ]
    with pytest.raises(judge.JudgeError, match="重复"):
        judge.judge_conversation(rows, fallback=True)
