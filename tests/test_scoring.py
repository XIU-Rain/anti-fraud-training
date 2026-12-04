# tests/test_scoring.py
from core.scoring import calculate_score


def test_all_safe():
    res = calculate_score("t1", "你好，今天天气不错", "{}")
    assert res.total >= 0
    assert res.source == "llm+rule"


def test_verification_code():
    res = calculate_score("t2", "把验证码发给我", "{}")
    assert any(h.label == "code" for h in res.hits)


def test_transfer_risk():
    res = calculate_score("t3", "赶紧转账给我", '{"labels":["transfer"]}')
    assert res.capped is True


def test_just_chat():
    res = calculate_score("t4", "晚上一起吃饭吗", "{}")
    assert len(res.hits) == 0


def test_empty_msg():
    res = calculate_score("t5", "", "{}")
    assert res.total >= 0


def test_duplicate_label():
    res = calculate_score("t6", "转账转账", '{"labels":["transfer"]}')
    # 去重后不会重复计分
    assert res.capped is True


def test_link_risk():
    res = calculate_score("t7", "点开 https://xxx.com", "{}")
    assert any(h.label == "link" for h in res.hits)


def test_screen_share():
    res = calculate_score("t8", "我们共享屏幕操作", "{}")
    assert any(h.label == "screen_share" for h in res.hits)


def test_bad_json_fallback():
    res = calculate_score("t9", "赶紧转账", "this is not json")
    assert res.source == "rule-only"


def test_negation_no_hit():
    res = calculate_score("t10", "不要转账给陌生人", "{}")
    assert len(res.hits) == 0
