# -*- coding: utf-8 -*-
"""隐私脱敏：日志、报错、演示导出里都不出现完整手机号 / 身份证 / 邮箱 / Key。

只做「字符串层面」的脱敏，不改变任何业务逻辑：
- 手机号 `13812345678` → `138****5678`
- 身份证 `110101199001011234` → `110101********1234`
- 邮箱 `zhang.san@example.com` → `z***@example.com`
- API Key `sk-abcdefgh12345678` → `sk-***`

用法：``from core.privacy import scrub; print(scrub(text))``
"""

from __future__ import annotations

import re
from typing import Any

_PHONE = re.compile(r"(?<!\d)(1[3-9]\d)\d{4}(\d{4})(?!\d)")
_ID_CARD = re.compile(r"(?<!\d)(\d{6})\d{8}(\d{3}[\dXx])(?!\d)")
_EMAIL = re.compile(r"([A-Za-z0-9._%+-])[A-Za-z0-9._%+-]*(@[A-Za-z0-9.-]+\.[A-Za-z]{2,})")
_API_KEY = re.compile(r"sk-[A-Za-z0-9_\-]{8,}")
_BANK_CARD = re.compile(r"(?<!\d)(\d{4})\d{8,11}(\d{4})(?!\d)")


def mask_phone(text: str) -> str:
    return _PHONE.sub(r"\1****\2", text)


def mask_id_card(text: str) -> str:
    return _ID_CARD.sub(r"\1********\2", text)


def mask_email(text: str) -> str:
    return _EMAIL.sub(r"\1***\2", text)


def mask_bank_card(text: str) -> str:
    return _BANK_CARD.sub(r"\1********\2", text)


def mask_api_key(text: str) -> str:
    return _API_KEY.sub("sk-***", text)


def scrub(value: Any) -> str:
    """统一入口：先抹 Key，再抹个人信息。输入可以是任意对象。"""
    text = str(value)
    text = mask_api_key(text)
    text = mask_id_card(text)
    text = mask_bank_card(text)
    text = mask_phone(text)
    text = mask_email(text)
    return text


def has_pii(text: str) -> bool:
    """是否含完整手机号 / 身份证 / 邮箱（用于隐私扫描，不用于展示）。"""
    return bool(_PHONE.search(text) or _ID_CARD.search(text) or _EMAIL.search(text))
