# -*- coding: utf-8 -*-
"""知识库：读取 12 张反诈速记卡（内容由 B 同学提供）。

B 交付前文件可能不存在，读取失败时返回空列表，页面展示「待补齐」空状态，
不会因为缺文件把整站拖崩。
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List

PROJECT_ROOT = Path(__file__).resolve().parent.parent
KNOWLEDGE_PATH = PROJECT_ROOT / "data" / "knowledge.json"

REQUIRED_FIELDS = ("id", "category", "title")


def _normalize_card(raw: Dict[str, Any]) -> Dict[str, Any]:
    """把各种可能的字段名统一成页面需要的形状。"""
    signals = raw.get("signals") or raw.get("risk_signals") or raw.get("evidence") or []
    actions = raw.get("actions") or raw.get("safe_actions") or raw.get("correct_actions") or []
    return {
        "id": str(raw.get("id") or ""),
        "category": str(raw.get("category") or "未分类"),
        "title": str(raw.get("title") or ""),
        "signals": [str(item) for item in signals if str(item).strip()],
        "actions": [str(item) for item in actions if str(item).strip()],
        "tags": [str(item) for item in (raw.get("tags") or []) if str(item).strip()],
    }


def load_knowledge(path: Path | str | None = None) -> List[Dict[str, Any]]:
    """读取知识卡；文件缺失或格式不对时返回空列表。"""
    target = Path(path) if path else KNOWLEDGE_PATH
    if not target.exists():
        return []
    try:
        payload = json.loads(target.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    raw_cards = payload.get("cards") if isinstance(payload, dict) else payload
    if not isinstance(raw_cards, list):
        return []
    cards = []
    for raw in raw_cards:
        if not isinstance(raw, dict):
            continue
        if not all(raw.get(field) for field in REQUIRED_FIELDS):
            continue
        cards.append(_normalize_card(raw))
    return cards


def group_by_category(cards: List[Dict[str, Any]]) -> Dict[str, List[Dict[str, Any]]]:
    """按骗局类型分组，保持文件里的先后顺序。"""
    groups: Dict[str, List[Dict[str, Any]]] = {}
    for card in cards:
        groups.setdefault(card["category"], []).append(card)
    return groups


def filter_cards(cards: List[Dict[str, Any]], query: str = "", category: str | None = None) -> List[Dict[str, Any]]:
    """按关键词（标题/信号/做法/标签）和类别过滤。"""
    keyword = (query or "").strip().lower()
    result = []
    for card in cards:
        if category and card["category"] != category:
            continue
        if keyword:
            haystack = " ".join(
                [card["title"], card["category"], " ".join(card["signals"]), " ".join(card["actions"]), " ".join(card["tags"])]
            ).lower()
            if keyword not in haystack:
                continue
        result.append(card)
    return result
