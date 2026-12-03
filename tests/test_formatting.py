"""证据高亮与转义的单元测试。"""

from core.formatting import escape_html, highlight_evidence


def test_escape_html_blocks_tags():
    assert escape_html("<b>hi</b>") == "&lt;b&gt;hi&lt;/b&gt;"
    assert escape_html('say "hi"') == "say &quot;hi&quot;"


def test_user_input_is_never_executed():
    body = highlight_evidence("<img src=x onerror=alert(1)> 请转账", ["请转账"], "high")
    assert "<img" not in body
    assert "&lt;img" in body
    assert '<mark class="evidence evidence-high">请转账</mark>' in body


def test_evidence_is_highlighted_once_per_occurrence():
    body = highlight_evidence("验证码很重要，验证码不能给", ["验证码"], "medium")
    assert body.count("<mark") == 2
    assert body.count("</mark>") == 2


def test_overlapping_evidence_does_not_nest_mark():
    body = highlight_evidence("请先转账 500 元", ["请先转账", "转账 500"], "high")
    assert body.count("<mark") == 1
    assert "请先转账 500" in body


def test_no_evidence_returns_escaped_text():
    body = highlight_evidence("普通内容 <b>", [], "low")
    assert body == "普通内容 &lt;b&gt;"


def test_evidence_outside_text_is_ignored():
    body = highlight_evidence("你好", ["不存在的句子"], "high")
    assert "<mark" not in body
