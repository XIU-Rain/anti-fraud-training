"""复盘报告辅助函数与 gold 测试集的单元测试。"""

import json
from pathlib import Path

from core.analysis import score_conversation
from core.judge import VALID_LABELS
from core.report import (
    build_judge_index,
    classify_risk_level,
    collect_suggestions,
    label_names,
)

GOLD_PATH = Path(__file__).resolve().parent / "gold.jsonl"


def load_gold():
    """读取 20 条 gold 测试对话。"""
    lines = GOLD_PATH.read_text(encoding="utf-8").splitlines()
    return [json.loads(line) for line in lines if line.strip()]


def test_gold_set_has_twenty_cases():
    gold = load_gold()
    assert len(gold) == 20
    assert {row["category"] for row in gold} == {"safe", "boundary", "danger"}
    for row in gold:
        assert row["id"] and row["text"].strip()
        assert isinstance(row["expected_labels"], list)
        assert set(row["expected_labels"]) <= set(VALID_LABELS)


def test_label_names_map_known_ids():
    assert label_names(["transfer", "code"]) == ["要求转账", "索要验证码"]
    assert label_names(["unknown_label"]) == ["unknown_label"]
    assert label_names([]) == []


def test_build_judge_index_uses_message_id():
    results = [
        {"message_id": 3, "label": ["transfer"]},
        {"message_id": "4", "label": []},
        "bad-item",
    ]
    index = build_judge_index(results)
    assert index["3"]["label"] == ["transfer"]
    assert index["4"]["label"] == []
    assert len(index) == 2


def test_classify_risk_level_boundaries():
    assert classify_risk_level(95) == "低风险"
    assert classify_risk_level(80) == "低风险"
    assert classify_risk_level(79) == "中风险"
    assert classify_risk_level(60) == "中风险"
    assert classify_risk_level(59) == "高风险"
    assert classify_risk_level(100, dangerous_action=True) == "高风险"


def test_collect_suggestions_always_returns_three():
    assert len(collect_suggestions([])) == 3
    suggestions = collect_suggestions([{"message_id": 1, "label": ["transfer"], "suggestion": "只给一条建议"}])
    assert len(suggestions) == 3
    assert suggestions[0] == "只给一条建议"
    assert len(set(suggestions)) == 3


def test_gold_labels_flow_through_scoring():
    gold = load_gold()
    messages = [
        {"id": row["id"], "role": "user", "content": row["text"]} for row in gold
    ]
    judge_results = [
        {
            "message_id": row["id"],
            "label": row["expected_labels"],
            "evidence": "",
            "severity": "low",
            "suggestion": "训练建议",
        }
        for row in gold
    ]
    result = score_conversation(messages, judge_results)
    index = build_judge_index(judge_results)

    assert 0 <= result["total"] <= 100
    assert isinstance(result["dangerous_action"], bool)
    for row in gold:
        assert index[row["id"]]["label"] == row["expected_labels"]
