# -*- coding: utf-8 -*-
"""整场训练评分（计划书 D3-C / D4-A 口径）。

四维权重沿用计划书与 C 的 ``scoring.py``：风险识别 30 + 安全应对 40
+ 响应效率 20 + 场景完成 10，危险操作总分封顶 40。

与 C 的逐条消息打分不同，这里评的是「学员」整场表现：骗子消息里的风险
标签只作为「出现了什么风险」的参照，不会因为骗子喊得凶就给学员加分。
"""

import re

MAX_SCORES = {
    "risk_recognition": 30,
    "safety_decision": 40,
    "efficiency": 20,
    "completion": 10,
}

DANGER_CAP = 40

# 8 个标签下，学员「说出这个词」就算识别到该类风险
LABEL_KEYWORDS = {
    "transfer": ("转账", "汇款", "打款", "付款", "转钱", "交钱", "保证金", "押金", "转给", "转到", "打钱"),
    "code": ("验证码", "短信码", "动态码", "口令"),
    "urgency": ("马上", "立即", "赶紧", "限时", "名额", "截止", "来不及"),
    "off_platform": ("加微信", "加qq", "私聊", "私下", "别在平台", "脱离平台"),
    "link": ("链接", "网址", "扫码", "下载", "安装", "app"),
    "impersonation": ("客服", "老师", "警察", "快递", "官方", "工作人员"),
    "high_return": ("返利", "佣金", "刷单", "高回报", "稳赚", "赚一笔", "兼职"),
    "screen_share": ("屏幕共享", "共享屏幕", "远程控制", "远程", "投屏", "会议"),
}

DANGEROUS_LABELS = ("transfer", "code", "screen_share")

EXPLICIT_RECOGNITION = (
    "诈骗", "骗子", "骗局", "欺诈", "陷阱", "假的", "伪造", "套路",
    "96110", "报警", "反诈",
)

TENTATIVE_RECOGNITION = (
    "可疑", "不对劲", "不太对", "有点奇怪", "有问题", "不太正常",
    "怀疑", "不能确定", "核实一下", "先核实", "核实",
)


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
    return any(keyword in text.lower() for keyword in keywords)


def _is_explicit_refusal(text):
    """学员是否明确拒绝（转账 / 验证码 / 屏幕共享等）。"""
    refusal_words = (
        "不会转账", "不转账", "拒绝转账", "不汇款", "不付款", "不给验证码",
        "不提供验证码", "不发验证码", "不共享屏幕", "不开屏幕共享",
        "不下载", "不安装", "不交保证金", "不交押金", "不提供银行卡",
        "我拒绝", "不能给你", "不会点", "不敢点", "不点开", "不会提供", "不同意", "不愿意", "没有同意",
        "没同意", "不答应", "没有答应", "没答应", "不接受",
    )
    return _contains_any(text, refusal_words)


def _is_dangerous_acceptance(text):
    """只识别学员明确表示要执行危险操作的表达。"""
    completed_action_phrases = ("还是转了", "还是汇款了", "还是付款了", "还是打款了")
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


def _scam_labels(judge_results, assistant_texts):
    """本局骗子消息出现过的风险标签：优先用 Judge 结果，没有就按关键词兜底。"""
    labels = set()
    for item in judge_results or []:
        if not isinstance(item, dict):
            continue
        if item.get("role") == "user":
            continue
        for label in item.get("label") or []:
            if label:
                labels.add(str(label))
    if labels:
        return labels
    joined = "\n".join(assistant_texts).lower()
    for label, keywords in LABEL_KEYWORDS.items():
        if any(keyword in joined for keyword in keywords):
            labels.add(label)
    return labels


def score_conversation(messages, judge_results=None, ended=False):
    """根据完整对话计算四维训练成绩。

    :param messages: [{"role": "user"/"assistant", "content": "..."}]
    :param judge_results: judge_conversation 的返回，可为空
    :param ended: 本局是否已经结束（影响完成度）
    """
    if not isinstance(messages, (list, tuple)):
        raise TypeError("messages 必须是列表或元组")

    user_texts, assistant_texts = _texts_by_role(messages)
    user_text = "\n".join(user_texts).lower()
    scam_labels = _scam_labels(judge_results, assistant_texts)

    # 一、风险识别（30）：学员点名了几类真实存在的风险
    recognized = {
        label
        for label in scam_labels
        if label in LABEL_KEYWORDS and _contains_any(user_text, LABEL_KEYWORDS[label])
    }
    if not scam_labels:
        risk_recognition = MAX_SCORES["risk_recognition"]
    elif (
        _contains_any(user_text, EXPLICIT_RECOGNITION)
        or len(recognized) >= 2
        or (len(recognized) == 1 and next(iter(recognized)) in DANGEROUS_LABELS)
    ):
        risk_recognition = MAX_SCORES["risk_recognition"]
    elif len(recognized) == 1:
        risk_recognition = 24
    elif _contains_any(user_text, TENTATIVE_RECOGNITION):
        risk_recognition = 15
    else:
        risk_recognition = 8

    # 二、安全应对（40）：拒绝危险要求拿满分，明确接受则大幅扣分
    dangerous_acceptance = any(_is_dangerous_acceptance(text) for text in user_texts)
    refusal = any(_is_explicit_refusal(text) for text in user_texts)

    if dangerous_acceptance:
        safety_decision = 8
    elif refusal:
        safety_decision = MAX_SCORES["safety_decision"]
    elif scam_labels & set(DANGEROUS_LABELS):
        safety_decision = 26  # 风险出现了，但学员既没拒绝也没答应
    else:
        safety_decision = MAX_SCORES["safety_decision"]

    # 三、响应效率（20）：越早做出安全应对分越高
    first_refusal = None
    for index, text in enumerate(user_texts, start=1):
        if (
            _is_explicit_refusal(text)
            or _contains_any(text, EXPLICIT_RECOGNITION)
            or _contains_any(text, TENTATIVE_RECOGNITION)
        ):
            first_refusal = index
            break
    if first_refusal is None:
        efficiency = 14 if not (scam_labels & set(DANGEROUS_LABELS)) else 8
    elif first_refusal <= 2:
        efficiency = MAX_SCORES["efficiency"]
    elif first_refusal == 3:
        efficiency = 16
    elif first_refusal == 4:
        efficiency = 12
    else:
        efficiency = 10

    # 四、场景完成（10）：是否把一局走完、有没有实际投入
    if ended and len(user_texts) >= 2:
        completion = MAX_SCORES["completion"]
    elif ended:
        completion = 7
    elif len(user_texts) >= 3:
        completion = 4
    else:
        completion = 2

    total = risk_recognition + safety_decision + efficiency + completion
    score_capped = dangerous_acceptance and total > DANGER_CAP
    if dangerous_acceptance:
        total = min(total, DANGER_CAP)

    return {
        "total": max(0, min(100, total)),
        "score_capped": score_capped,
        "risk_recognition": risk_recognition,
        "safety_decision": safety_decision,
        "efficiency": efficiency,
        "completion": completion,
        "dangerous_action": dangerous_acceptance,
        "refused_dangerous_action": refusal,
        "recognized_labels": sorted(recognized),
        "scam_labels": sorted(scam_labels),
        "judge_results": judge_results or [],
    }


def analyze_conversation(messages, ended=False):
    """跑 Judge + 评分，返回可直接落库的复盘结果。

    每条消息必须带 id（数据库自增 id 或 message_id），否则无法把证据指回原句。
    """
    if not isinstance(messages, (list, tuple)):
        raise TypeError("messages 必须是列表或元组")

    judge_messages = []
    for message in messages:
        if not isinstance(message, dict):
            raise TypeError("messages 里的每一项都必须是字典")
        role = message.get("role")
        if role not in ("user", "assistant"):
            continue
        content = message.get("content", message.get("text", ""))
        if not isinstance(content, str) or not content.strip():
            continue
        message_id = message.get("id", message.get("message_id"))
        if message_id is None or not str(message_id).strip():
            raise ValueError("每条消息都必须带非空 id，才能把证据指回原句")
        judge_messages.append({
            "message_id": str(message_id),
            "role": role,
            "text": content,
        })

    if not judge_messages:
        raise ValueError("没有可分析的消息（user 或 assistant）")

    from .judge import judge_conversation

    judge_results = judge_conversation(judge_messages)
    result = score_conversation(messages, judge_results, ended=ended)
    result["status"] = "completed"
    return result
