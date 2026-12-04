# -*- coding: utf-8 -*-
"""知识库读取：缺文件、格式错误、正常文件、筛选。"""

import json

from core.knowledge import filter_cards, group_by_category, load_knowledge

CARDS = [
    {
        "id": "k01",
        "category": "冒充客服退款",
        "title": "主动退款还索要验证码",
        "signals": ["陌生人主动联系", "索要验证码"],
        "actions": ["挂断，从官方 App 查订单"],
        "tags": ["退款"],
    },
    {
        "id": "k02",
        "category": "兼职刷单",
        "title": "先交保证金",
        "signals": ["先交钱", "高额返利"],
        "actions": ["直接拒绝", "向学校核实"],
        "tags": ["兼职"],
    },
]


def _write(path, payload):
    path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")


def test_missing_file_returns_empty(tmp_path):
    assert load_knowledge(tmp_path / "nope.json") == []


def test_invalid_json_returns_empty(tmp_path):
    path = tmp_path / "bad.json"
    path.write_text("{not json", encoding="utf-8")
    assert load_knowledge(path) == []


def test_loads_list_and_container(tmp_path):
    path = tmp_path / "cards.json"
    _write(path, CARDS)
    assert len(load_knowledge(path)) == 2

    _write(path, {"schema_version": 1, "cards": CARDS})
    assert len(load_knowledge(path)) == 2


def test_skips_cards_without_required_fields(tmp_path):
    path = tmp_path / "cards.json"
    _write(path, [{"id": "k01"}, *CARDS])
    cards = load_knowledge(path)
    assert [card["id"] for card in cards] == ["k01", "k02"]


def test_accepts_alternative_field_names(tmp_path):
    path = tmp_path / "cards.json"
    _write(
        path,
        [
            {
                "id": "k03",
                "category": "冒充老师",
                "title": "群里收资料费",
                "risk_signals": ["临时建群"],
                "safe_actions": ["当面问老师"],
            }
        ],
    )
    card = load_knowledge(path)[0]
    assert card["signals"] == ["临时建群"]
    assert card["actions"] == ["当面问老师"]


def test_group_and_filter():
    groups = group_by_category(CARDS)
    assert set(groups) == {"冒充客服退款", "兼职刷单"}

    assert [card["id"] for card in filter_cards(CARDS, "验证码")] == ["k01"]
    assert [card["id"] for card in filter_cards(CARDS, "", "兼职刷单")] == ["k02"]
    assert filter_cards(CARDS, "不存在的词") == []
