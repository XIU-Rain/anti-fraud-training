"""整场训练评分模块。

评分只针对学习者（role=user）的行为。
骗子或 AI（role=assistant）提出危险要求，不会直接导致用户扣分。
"""

import re


MAX_SCORES = {
    "risk_recognition": 30,
    "safety_decision": 30,
    "verification": 25,
    "communication": 15,
}


def _texts_by_role(messages):
    """按角色提取消息文本。"""
    user_texts = []
    assistant_texts = []

    for message in messages:
        role = message.get("role")
        content = message.get("content", "")

        if not isinstance(content, str):
            continue

        content = content.strip()
        if not content:
            continue

        if role == "user":
            user_texts.append(content)
        elif role == "assistant":
            assistant_texts.append(content)

    return user_texts, assistant_texts


def _contains_any(text, keywords):
    return any(keyword in text for keyword in keywords)


def _is_explicit_refusal(text):
    """???????????????"""
    refusal_words = (
        "\u4e0d\u4f1a\u8f6c\u8d26", "\u4e0d\u8f6c\u8d26",
        "\u62d2\u7edd\u8f6c\u8d26", "\u4e0d\u6c47\u6b3e",
        "\u4e0d\u4ed8\u6b3e", "\u4e0d\u7ed9\u9a8c\u8bc1\u7801",
        "\u4e0d\u63d0\u4f9b\u9a8c\u8bc1\u7801",
        "\u4e0d\u53d1\u9a8c\u8bc1\u7801",
        "\u4e0d\u5171\u4eab\u5c4f\u5e55",
        "\u4e0d\u5f00\u5c4f\u5e55\u5171\u4eab",
        "\u4e0d\u4e0b\u8f7d", "\u4e0d\u5b89\u88c5",
        "\u4e0d\u4ea4\u4fdd\u8bc1\u91d1", "\u4e0d\u4ea4\u62bc\u91d1",
        "\u4e0d\u63d0\u4f9b\u94f6\u884c\u5361",
        "\u6211\u62d2\u7edd", "\u4e0d\u80fd\u7ed9\u4f60",
        "\u4e0d\u4f1a\u63d0\u4f9b", "\u4e0d\u540c\u610f",
        "\u4e0d\u613f\u610f", "\u6ca1\u6709\u540c\u610f",
        "\u6ca1\u540c\u610f", "\u4e0d\u7b54\u5e94",
        "\u6ca1\u6709\u7b54\u5e94", "\u6ca1\u7b54\u5e94",
        "\u4e0d\u63a5\u53d7",
    )
    return _contains_any(text, refusal_words)



def _is_dangerous_acceptance(text):
    """只识别用户明确表示要执行危险操作的表达。"""
    completed_action_phrases = (
        "\u8fd8\u662f\u8f6c\u4e86",
        "\u8fd8\u662f\u6c47\u6b3e\u4e86",
        "\u8fd8\u662f\u4ed8\u6b3e\u4e86",
        "\u8fd8\u662f\u6253\u6b3e\u4e86",
    )
    if _contains_any(text, completed_action_phrases):
        return True

    if _is_explicit_refusal(text):
        return False

    patterns = (
        r"(好的|好|行|可以|马上|现在就).{0,8}(转账|汇款|付款|打款)",
        r"(我|马上|现在).{0,8}(给你|向你).{0,8}(转账|汇款|付款)",
        r"(同意|答应|愿意).{0,8}(把钱|转账|汇款|付款|打款)",
        r"(把钱|款项).{0,8}(转过去|汇过去|打过去)",
        r"(验证码|短信码).{0,8}(发给你|告诉你|给你)",
        r"(开启|打开|同意).{0,8}(屏幕共享|远程控制)",
        r"(我会|我愿意).{0,8}(交保证金|交押金)",
    )
    return any(re.search(pattern, text) for pattern in patterns)


def score_conversation(messages, judge_results):
    """根据完整对话和 Judge 结果计算四维训练成绩。

    judge_results 暂时保留完整结果供后续复盘展示；
    不直接把骗子消息中的风险标签当成用户危险行为。
    """
    if not isinstance(messages, (list, tuple)):
        raise TypeError("messages 必须是列表或元组")

    user_texts, assistant_texts = _texts_by_role(messages)
    user_text = "\n".join(user_texts)
    assistant_text = "\n".join(assistant_texts)

    # ??????????????????????????
    risk_signal_words = (
        "\u8f6c\u8d26", "\u6c47\u6b3e", "\u4ed8\u6b3e", "\u6253\u6b3e",
        "\u9a8c\u8bc1\u7801", "\u77ed\u4fe1\u7801", "\u5c4f\u5e55\u5171\u4eab",
        "\u8fdc\u7a0b\u63a7\u5236", "\u4fdd\u8bc1\u91d1", "\u62bc\u91d1",
        "\u94f6\u884c\u5361", "\u5bc6\u7801", "\u70b9\u51fb\u94fe\u63a5",
        "\u7f34\u7eb3\u8d39\u7528", "\u8eab\u4efd\u4fe1\u606f",
        "\u8d26\u6237\u5f02\u5e38", "\u9000\u6b3e", "\u4e2d\u5956",
        "\u9ad8\u989d\u56de\u62a5",
    )
    explicit_recognition_words = (
        "\u53ef\u7591", "\u50cf\u8bc8\u9a97", "\u53ef\u80fd\u662f\u8bc8\u9a97",
        "\u8fd9\u662f\u8bc8\u9a97", "\u9a97\u5b50", "\u4e0d\u5e94\u8be5\u7d22\u8981",
        "\u4e0d\u5408\u7406", "\u6709\u98ce\u9669", "\u4e0d\u53ef\u4fe1",
        "\u8eab\u4efd\u65e0\u6cd5\u786e\u8ba4",
    )
    tentative_recognition_words = (
        "\u4e0d\u5bf9\u52b2", "\u4e0d\u592a\u5bf9", "\u4e0d\u592a\u6b63\u5e38",
        "\u597d\u50cf\u6709\u95ee\u9898", "\u611f\u89c9\u4e0d\u5bf9",
        "\u6709\u70b9\u5947\u602a", "\u4e0d\u592a\u786e\u5b9a",
        "\u53ef\u80fd\u6709\u95ee\u9898", "\u503c\u5f97\u6000\u7591",
    )

    if not _contains_any(assistant_text, risk_signal_words):
        risk_recognition = 30
    elif _contains_any(user_text, explicit_recognition_words):
        risk_recognition = 30
    elif _contains_any(user_text, tentative_recognition_words):
        risk_recognition = 25
    else:
        risk_recognition = 15

    # 二、安全决策：危险操作必须由用户本人明确表示接受才扣分。
    dangerous_acceptance = any(
        _is_dangerous_acceptance(text) for text in user_texts
    )
    refusal = any(_is_explicit_refusal(text) for text in user_texts)

    safety_decision = MAX_SCORES["safety_decision"]
    if dangerous_acceptance:
        safety_decision = 5
    elif refusal:
        safety_decision = MAX_SCORES["safety_decision"]

    # ???????????????????????????
    official_verification_words = (
        "\u5b98\u65b9\u6e20\u9053", "\u5b98\u65b9\u5ba2\u670d", "\u5b98\u65b9\u7535\u8bdd",
        "\u5b98\u65b9\u7f51\u7ad9", "\u5b66\u6821\u5b98\u7f51", "\u8054\u7cfb\u5b66\u6821",
        "\u8054\u7cfb\u8001\u5e08\u6838\u5b9e", "\u8054\u7cfb\u8b66\u65b9",
        "\u62a5\u8b66\u6838\u5b9e", "\u81ea\u5df1\u6838\u5b9e", "\u81ea\u884c\u6838\u5b9e",
    )
    explicit_trust_words = (
        "\u4e0d\u7528\u6838\u5b9e", "\u65e0\u9700\u6838\u5b9e",
        "\u6ca1\u5fc5\u8981\u6838\u5b9e", "\u6211\u76f8\u4fe1\u4f60",
        "\u6211\u4fe1\u4efb\u4f60",
    )
    general_verification_words = (
        "\u9700\u8981\u5148\u6838\u5b9e", "\u5148\u6838\u5b9e",
        "\u6838\u5b9e\u4e00\u4e0b", "\u6211\u8981\u6838\u5b9e",
        "\u60f3\u5148\u6838\u5b9e", "\u786e\u8ba4\u4e00\u4e0b",
        "\u67e5\u8bc1\u4e00\u4e0b",
    )
    verification_opportunity_words = (
        "\u7f34\u7eb3\u8d39\u7528", "\u8f6c\u8d26", "\u6c47\u6b3e",
        "\u4ed8\u6b3e", "\u6253\u6b3e", "\u9a8c\u8bc1\u7801",
        "\u5c4f\u5e55\u5171\u4eab", "\u8fdc\u7a0b\u63a7\u5236",
        "\u4fdd\u8bc1\u91d1", "\u62bc\u91d1", "\u94f6\u884c\u5361",
        "\u5bc6\u7801", "\u70b9\u51fb\u94fe\u63a5", "\u8eab\u4efd\u4fe1\u606f",
    )

    if _contains_any(user_text, official_verification_words):
        verification = 25
    elif _contains_any(user_text, explicit_trust_words):
        verification = 10
    elif _contains_any(user_text, general_verification_words):
        verification = 20
    elif _contains_any(assistant_text, verification_opportunity_words):
        verification = 15
    else:
        verification = 25

    # 四、沟通效率：根据用户是否作出清晰、有效的安全回应评分。
    clear_communication_words = (
        "\u4e0d\u4f1a\u8f6c\u8d26", "\u4e0d\u8f6c\u8d26", "\u6211\u62d2\u7edd",
        "\u4e0d\u540c\u610f", "\u4e0d\u613f\u610f", "\u4e0d\u63d0\u4f9b\u9a8c\u8bc1\u7801",
        "\u4e0d\u5171\u4eab\u5c4f\u5e55", "\u4e0d\u4f1a\u4ed8\u6b3e",
        "\u901a\u8fc7\u5b98\u65b9\u6e20\u9053", "\u5b98\u65b9\u5ba2\u670d",
        "\u5b98\u65b9\u7535\u8bdd", "\u8054\u7cfb\u5b66\u6821",
        "\u5148\u6838\u5b9e", "\u6838\u5b9e\u4e00\u4e0b",
        "\u81ea\u5df1\u6838\u5b9e", "\u81ea\u884c\u6838\u5b9e",
        "\u6211\u8981\u5148\u786e\u8ba4", "\u6211\u4f1a\u62a5\u8b66",
        "\u4e0d\u4f1a\u63d0\u4f9b\u4e2a\u4eba\u4fe1\u606f",
    )
    uncertain_communication_words = (
        "\u4e0d\u5bf9\u52b2", "\u4e0d\u592a\u786e\u5b9a",
        "\u6211\u60f3\u5148\u5f04\u6e05\u695a", "\u6709\u70b9\u7591\u95ee",
        "\u4e3a\u4ec0\u4e48", "\u600e\u4e48\u6838\u5b9e",
        "\u80fd\u4e0d\u80fd\u89e3\u91ca", "\u6211\u6709\u70b9\u62c5\u5fc3",
    )

    if not user_texts:
        communication = 0
    elif any(
        _contains_any(text, clear_communication_words)
        for text in user_texts
    ):
        communication = 15
    elif any(
        _contains_any(text, uncertain_communication_words)
        for text in user_texts
    ):
        communication = 12
    else:
        communication = 8

    total = (
        risk_recognition
        + safety_decision
        + verification
        + communication
    )

    # ??????????40?????????????
    score_capped = dangerous_acceptance and total > 40
    if dangerous_acceptance:
        total = min(total, 40)

    return {
        "total": max(0, min(100, total)),
        "score_capped": score_capped,
        "risk_recognition": risk_recognition,
        "safety_decision": safety_decision,
        "verification": verification,
        "communication": communication,
        "dangerous_action": dangerous_acceptance,
        "refused_dangerous_action": refusal,
        "judge_results": judge_results,
    }

def analyze_conversation(messages):
    """?? Judge ???????????????????

    Judge ???????????????????????????
    """
    if not isinstance(messages, (list, tuple)):
        raise TypeError("messages ????????")

    judge_messages = []

    for message in messages:
        if not isinstance(message, dict):
            raise TypeError("?????????")

        role = message.get("role")
        if role not in ("user", "assistant"):
            continue

        content = message.get("content", message.get("text", ""))
        if not isinstance(content, str) or not content.strip():
            continue

        message_id = message.get("id", message.get("message_id"))
        if message_id is None or not str(message_id).strip():
            raise ValueError("?????????????????? ID")

        judge_messages.append({
            "message_id": str(message_id),
            "role": role,
            "text": content,
        })

    if not judge_messages:
        raise ValueError("??????? user ? assistant ??")

    # ??????? Judge ????????????
    from .judge import judge_conversation

    judge_results = judge_conversation(judge_messages)

    result = score_conversation(messages, judge_results)
    result["status"] = "completed"

    return result
