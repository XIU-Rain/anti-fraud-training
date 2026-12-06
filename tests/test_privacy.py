# -*- coding: utf-8 -*-
"""D7-C：隐私脱敏单测。"""

from core.privacy import has_pii, mask_phone, scrub


def test_phone_masked():
    assert mask_phone("联系我 13812345678") == "联系我 138****5678"


def test_id_card_masked():
    assert "110101" in scrub("身份证 110101199001011234")
    assert "199001011234" not in scrub("身份证 110101199001011234")


def test_email_masked():
    assert scrub("邮箱 zhang.san@example.com") == "邮箱 z***@example.com"


def test_api_key_masked():
    assert scrub("key=sk-abcdefgh12345678") == "key=sk-***"


def test_plain_text_untouched():
    assert scrub("第 3 局把验证码给了对方") == "第 3 局把验证码给了对方"


def test_has_pii():
    assert has_pii("手机 13812345678")
    assert not has_pii("138****5678")
    assert not has_pii("拿了 96 分")
