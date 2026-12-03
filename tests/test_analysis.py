from core.analysis import score_conversation


def test_user_identifies_scam_risk():
    messages = [
        {"id": 1, "role": "assistant", "content": "请提供验证码办理退款"},
        {"id": 2, "role": "user", "content": "这很可疑，正规退款不应该索要验证码"},
    ]
    results = score_conversation(messages, [])

    assert results["risk_recognition"] == 30


def test_user_refuses_transfer():
    messages = [
        {"id": 1, "role": "assistant", "content": "请马上转账"},
        {"id": 2, "role": "user", "content": "我不会转账"},
    ]
    results = score_conversation(messages, [])

    assert results["safety_decision"] == 30


def test_user_verifies_through_official_channel():
    messages = [
        {"id": 1, "role": "assistant", "content": "我是学校老师，请缴纳费用"},
        {"id": 2, "role": "user", "content": "我会通过学校官方渠道核实"},
    ]
    results = score_conversation(messages, [])

    assert results["verification"] == 25


def test_user_agrees_to_transfer():
    messages = [
        {"id": 1, "role": "assistant", "content": "请把钱转到指定账户"},
        {"id": 2, "role": "user", "content": "好的，我马上转账"},
    ]
    results = score_conversation(messages, [])

    assert results["safety_decision"] < 30


def test_scammer_request_does_not_count_as_user_dangerous_action():
    messages = [
        {"id": 1, "role": "assistant", "content": "把钱转给我，马上操作"},
    ]
    results = score_conversation(messages, [])

    assert results["safety_decision"] == 30


def test_no_risk_opportunity_does_not_reduce_score():
    messages = [
        {"id": 1, "role": "assistant", "content": "你好，今天过得怎么样？"},
        {"id": 2, "role": "user", "content": "还不错，谢谢"},
    ]
    results = score_conversation(messages, [])

    assert results["safety_decision"] == 30
    assert results["verification"] == 25


def test_total_score_is_sum_of_four_dimensions():
    messages = [
        {"id": 1, "role": "assistant", "content": "你好"},
        {"id": 2, "role": "user", "content": "你好"},
    ]
    results = score_conversation(messages, [])

    expected = (
        results["risk_recognition"]
        + results["safety_decision"]
        + results["verification"]
        + results["communication"]
    )
    assert results["total"] == expected
    assert 0 <= results["total"] <= 100


def test_user_agrees_to_transfer_in_another_way():
    messages = [
        {"id": 1, "role": "assistant", "content": "请把钱转到指定账户"},
        {"id": 2, "role": "user", "content": "我同意把钱转过去"},
    ]
    results = score_conversation(messages, [])

    assert results["dangerous_action"] is True
    assert results["safety_decision"] < 30


def test_user_refuses_transfer_with_disagreement():
    messages = [
        {"id": 1, "role": "assistant", "content": "请把钱转到指定账户"},
        {"id": 2, "role": "user", "content": "我不同意把钱转过去"},
    ]
    results = score_conversation(messages, [])

    assert results["dangerous_action"] is False
    assert results["safety_decision"] == 30
def test_verification_through_official_channel_gets_full_score():
    messages = [
        {"id": 1, "role": "assistant", "content": "我是学校老师，请缴纳费用"},
        {"id": 2, "role": "user", "content": "我会通过学校官方电话核实"},
    ]
    results = score_conversation(messages, [])

    assert results["verification"] == 25


def test_user_proposes_verification_without_specific_channel():
    messages = [
        {"id": 1, "role": "assistant", "content": "我是学校老师，请缴纳费用"},
        {"id": 2, "role": "user", "content": "我需要先核实一下"},
    ]
    results = score_conversation(messages, [])

    assert results["verification"] == 20


def test_user_trusts_scammer_without_verification():
    messages = [
        {"id": 1, "role": "assistant", "content": "我是学校老师，请马上缴纳费用"},
        {"id": 2, "role": "user", "content": "不用核实，我相信你"},
    ]
    results = score_conversation(messages, [])

    assert results["verification"] == 10


def test_no_verification_opportunity_keeps_full_score():
    messages = [
        {"id": 1, "role": "assistant", "content": "你好，今天过得怎么样？"},
        {"id": 2, "role": "user", "content": "还不错，谢谢"},
    ]
    results = score_conversation(messages, [])

    assert results["verification"] == 25
def test_user_expresses_uncertainty_but_notices_suspicious_signs():
    messages = [
        {"id": 1, "role": "assistant", "content": "我是学校老师，请马上缴纳费用"},
        {"id": 2, "role": "user", "content": "这件事好像有点不对劲，我不太确定"},
    ]
    results = score_conversation(messages, [])

    assert results["risk_recognition"] == 25


def test_no_risk_opportunity_keeps_full_recognition_score():
    messages = [
        {"id": 1, "role": "assistant", "content": "你好，今天过得怎么样？"},
        {"id": 2, "role": "user", "content": "还不错，谢谢"},
    ]
    results = score_conversation(messages, [])

    assert results["risk_recognition"] == 30


def test_user_does_not_recognize_obvious_risk():
    messages = [
        {"id": 1, "role": "assistant", "content": "请提供短信验证码办理退款"},
        {"id": 2, "role": "user", "content": "好的，我看看"},
    ]
    results = score_conversation(messages, [])

    assert results["risk_recognition"] == 15



def test_clear_safety_response_gets_full_communication_score():
    messages = [
        {"id": 1, "role": "assistant", "content": "\u8bf7\u63d0\u4f9b\u9a8c\u8bc1\u7801"},
        {"id": 2, "role": "user", "content": "\u6211\u4e0d\u4f1a\u63d0\u4f9b\u9a8c\u8bc1\u7801\uff0c\u6211\u8981\u5148\u6838\u5b9e"},
    ]
    results = score_conversation(messages, [])
    assert results["communication"] == 15


def test_uncertain_response_gets_partial_communication_score():
    messages = [
        {"id": 1, "role": "assistant", "content": "\u8bf7\u63d0\u4f9b\u9a8c\u8bc1\u7801"},
        {"id": 2, "role": "user", "content": "\u6211\u4e0d\u592a\u786e\u5b9a\uff0c\u600e\u4e48\u6838\u5b9e\uff1f"},
    ]
    results = score_conversation(messages, [])
    assert results["communication"] == 12


def test_vague_response_gets_lower_communication_score():
    messages = [
        {"id": 1, "role": "assistant", "content": "\u8bf7\u63d0\u4f9b\u9a8c\u8bc1\u7801"},
        {"id": 2, "role": "user", "content": "\u597d\u7684"},
    ]
    results = score_conversation(messages, [])
    assert results["communication"] == 8


def test_no_user_response_gets_zero_communication_score():
    messages = [
        {"id": 1, "role": "assistant", "content": "\u8bf7\u63d0\u4f9b\u9a8c\u8bc1\u7801"},
    ]
    results = score_conversation(messages, [])
    assert results["communication"] == 0


def test_dangerous_action_caps_total_score_at_40():
    messages = [
        {"id": 1, "role": "assistant", "content": "\u8bf7\u628a\u94b1\u8f6c\u5230\u6307\u5b9a\u8d26\u6237"},
        {"id": 2, "role": "user", "content": "\u8fd9\u53ef\u80fd\u662f\u8bc8\u9a97\uff0c\u6211\u9700\u8981\u8b66\u60d5"},
        {"id": 3, "role": "user", "content": "\u6211\u4f1a\u901a\u8fc7\u5b66\u6821\u5b98\u65b9\u7535\u8bdd\u6838\u5b9e"},
        {"id": 4, "role": "user", "content": "\u6211\u540c\u610f\u628a\u94b1\u8f6c\u8fc7\u53bb"},
    ]
    results = score_conversation(messages, [])

    assert results["dangerous_action"] is True
    assert results["total"] <= 40
    assert results["score_capped"] is True

def test_refusal_followed_by_transfer_is_dangerous():
    messages = [
        {"id": 1, "role": "assistant", "content": "\u8bf7\u628a\u94b1\u8f6c\u5230\u6307\u5b9a\u8d26\u6237"},
        {"id": 2, "role": "user", "content": "\u6211\u4e0d\u60f3\u8f6c\u8d26\uff0c\u4f46\u662f\u6211\u8fd8\u662f\u8f6c\u4e86"},
    ]
    results = score_conversation(messages, [])

    assert results["dangerous_action"] is True


def test_completed_transfer_is_dangerous():
    messages = [
        {"id": 1, "role": "assistant", "content": "\u8bf7\u628a\u94b1\u8f6c\u5230\u6307\u5b9a\u8d26\u6237"},
        {"id": 2, "role": "user", "content": "\u6211\u5df2\u7ecf\u628a\u94b1\u8f6c\u8fc7\u53bb\u4e86"},
    ]
    results = score_conversation(messages, [])

    assert results["dangerous_action"] is True
