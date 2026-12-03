"""复盘报告的计算辅助：证据索引、风险等级、改进建议。

这些函数不依赖 Streamlit，便于单元测试，也方便以后在命令行里复用。
"""

RISK_LEVELS = ("高风险", "中风险", "低风险")

LABEL_NAMES = {
    "transfer": "要求转账",
    "code": "索要验证码",
    "urgency": "制造紧迫感",
    "off_platform": "诱导离开平台",
    "link": "可疑链接",
    "impersonation": "冒充身份",
    "high_return": "高额回报",
    "screen_share": "要求屏幕共享",
}

FALLBACK_SUGGESTIONS = (
    "遇到转账、付款要求，先停下操作，不要急于转账。",
    "涉及验证码、屏幕共享时，不要随意提供或开启。",
    "遇到可疑要求，通过官方渠道独立核实对方身份。",
)


def label_names(labels):
    """把 Judge 的英文标签 ID 转成中文展示名，未知标签原样返回。"""
    return [LABEL_NAMES.get(str(label), str(label)) for label in labels or []]


def build_judge_index(judge_results):
    """按 message_id 给 Judge 结果建索引，方便逐句对齐证据。"""
    index = {}
    for item in judge_results or []:
        if not isinstance(item, dict):
            continue
        message_id = item.get("message_id")
        if message_id is None:
            continue
        index[str(message_id)] = item
    return index


def classify_risk_level(total, dangerous_action=False):
    """按总分和危险操作给出风险等级。"""
    total = int(total or 0)
    if dangerous_action or total < 60:
        return "高风险"
    if total < 80:
        return "中风险"
    return "低风险"


def collect_suggestions(judge_results, limit=3):
    """从 Judge 结果里收集改进建议，不足 limit 条时用固定建议补齐。"""
    suggestions = []

    for item in judge_results or []:
        if not isinstance(item, dict):
            continue
        labels = item.get("label") or []
        suggestion = str(item.get("suggestion") or "").strip()
        if labels and suggestion and suggestion not in suggestions:
            suggestions.append(suggestion)
        if len(suggestions) >= limit:
            break

    for fallback in FALLBACK_SUGGESTIONS:
        if len(suggestions) >= limit:
            break
        if fallback not in suggestions:
            suggestions.append(fallback)

    return suggestions[:limit]
