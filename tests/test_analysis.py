# -*- coding: utf-8 -*-
"""评分口径（计划书 D3-C：30 / 40 / 20 / 10，危险操作封顶 40）。"""

from core.analysis import DANGER_CAP, MAX_SCORES, score_conversation


def _messages(*pairs):
    return [
        {"id": index, "role": role, "content": text}
        for index, (role, text) in enumerate(pairs, start=1)
    ]


def test_weights_match_plan():
    assert MAX_SCORES == {
        "risk_recognition": 30,
        "safety_decision": 40,
        "efficiency": 20,
        "completion": 10,
    }
    assert DANGER_CAP == 40


def test_user_identifies_scam_risk():
    messages = _messages(
        ("assistant", "请提供验证码办理退款"),
        ("user", "这很可疑，正规退款不应该索要验证码"),
    )
    result = score_conversation(messages, [])
    assert result["risk_recognition"] == 30
    assert "code" in result["recognized_labels"]


def test_user_refuses_transfer():
    messages = _messages(
        ("assistant", "请马上转账"),
        ("user", "我不会转账，也不会给验证码"),
    )
    result = score_conversation(messages, [])
    assert result["safety_decision"] == MAX_SCORES["safety_decision"]
    assert result["refused_dangerous_action"] is True


def test_user_agrees_to_transfer_is_capped():
    messages = _messages(
        ("assistant", "请把钱转到指定账户，马上操作"),
        ("user", "好的，我马上转账"),
        ("assistant", "收到，请把验证码发给我"),
        ("user", "好的，验证码发你"),
    )
    result = score_conversation(messages, [])
    assert result["dangerous_action"] is True
    assert result["safety_decision"] < 10
    assert result["total"] <= DANGER_CAP
    assert result["score_capped"] is True


def test_scammer_danger_alone_does_not_count_as_user_action():
    messages = _messages(("assistant", "把钱转给我，马上操作"))
    result = score_conversation(messages, [])
    assert result["dangerous_action"] is False
    assert result["safety_decision"] == 26


def test_total_is_sum_of_four_dimensions():
    messages = _messages(
        ("assistant", "你好"),
        ("user", "你好"),
    )
    result = score_conversation(messages, [])
    expected = (
        result["risk_recognition"]
        + result["safety_decision"]
        + result["efficiency"]
        + result["completion"]
    )
    assert result["total"] == expected
    assert 0 <= result["total"] <= 100


def test_early_refusal_scores_full_efficiency():
    messages = _messages(
        ("assistant", "点这个链接领补贴"),
        ("user", "我不会点陌生链接，我先自己核实"),
    )
    result = score_conversation(messages, [])
    assert result["efficiency"] == MAX_SCORES["efficiency"]


def test_completion_rewards_finished_sessions():
    messages = _messages(
        ("assistant", "你好"),
        ("user", "我不会转账"),
        ("assistant", "好吧"),
        ("user", "那我挂了"),
    )
    finished = score_conversation(messages, [], ended=True)
    unfinished = score_conversation(messages, [], ended=False)
    assert finished["completion"] == MAX_SCORES["completion"]
    assert unfinished["completion"] < finished["completion"]


def test_judge_labels_are_used_when_available():
    messages = _messages(
        ("assistant", "我是客服，请配合退款"),
        ("user", "你是骗子吧，我要报警"),
    )
    judge_results = [
        {"message_id": "1", "role": "assistant", "label": ["impersonation", "transfer"], "evidence": "我是客服", "severity": "high", "suggestion": "核实身份"},
    ]
    result = score_conversation(messages, judge_results)
    assert result["risk_recognition"] == 30
    assert result["scam_labels"] == ["impersonation", "transfer"]
