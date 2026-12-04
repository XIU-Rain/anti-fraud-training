# -*- coding: utf-8 -*-
"""B 线 D5 知识卡口径自查（只读校验，不改任何公共文件）。

口径来源：D5-B 文案素材 v1.0 第一节 + develop 860ace4 实测。
运行：python tests/validate_knowledge_d5.py
"""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from core.knowledge import load_knowledge  # develop 版加载器（本地逐字副本）

LEGAL = {
    "transfer", "code", "urgency", "off_platform",
    "link", "impersonation", "high_return", "screen_share",
}
SCHEMA_TYPES = {
    "冒充客服退款", "兼职刷单", "冒充老师收费",
    "游戏装备低价交易", "校园贷 / 助学金", "冒充公检法",
}
CURRENT_TYPES = {"冒充客服退款", "兼职刷单", "冒充老师收费"}
FIELDS = {"id", "category", "title", "risk_signals", "safe_actions", "tags"}


def main() -> int:
    payload = json.loads((ROOT / "data" / "knowledge.json").read_text(encoding="utf-8"))
    cards = payload.get("cards") if isinstance(payload, dict) else payload
    assert isinstance(cards, list) and len(cards) == 12, "必须 12 张卡"
    assert [c["id"] for c in cards] == [f"k{i:02d}" for i in range(1, 13)], "id 须为 k01–k12"

    cats = {}
    for c in cards:
        assert set(c) == FIELDS, (c["id"], "字段须固定六项")
        sig = c["risk_signals"]
        assert sig and set(sig) <= LEGAL and len(set(sig)) == len(sig), (c["id"], "标签须合法且去重")
        assert len(c["safe_actions"]) >= 2, (c["id"], "正确做法至少2条")
        assert all(isinstance(a, str) and a.strip() for a in c["safe_actions"] + c["tags"]), c["id"]
        assert "fictional_training_example" in c["tags"], (c["id"], "来源标注须在 tags")
        n = len(c["title"]) + sum(len(a) for a in c["safe_actions"])
        assert 80 <= n <= 120, (c["id"], f"字数 {n} 不在 80–120")
        cats.setdefault(c["category"], []).append(c)

    assert len(cats) == 6 and all(len(v) == 2 for v in cats.values()), "须 6 类 × 2 张"
    for cat, pair in cats.items():
        a, b = (set(p["tags"]) for p in pair)
        assert ("识别信号" in a) != ("识别信号" in b), (cat, "须一张识别信号一张正确做法")
        assert ("正确做法" in a) != ("正确做法" in b), cat
    assert CURRENT_TYPES <= set(cats), "三类现行场景必须覆盖"

    text = json.dumps(cards, ensure_ascii=False)
    assert not re.search(r"https?://|www\.", text), "不得出现真实链接"
    assert not re.findall(r"(?<!\d)(1[3-9]\d{9}|0\d{2,3}-?\d{7,8})(?!\d)", text), "不得出现真实电话"
    assert not re.search(r"\d{12,}", text), "不得出现卡号类长数字"

    loaded = load_knowledge()
    assert len(loaded) == 12 and all(c["signals"] and c["actions"] for c in loaded), "develop 加载器须 12/12"

    print("OK knowledge_d5 cards=12 categories=6x2 legal_ids chars=80-120 loader=12/12 no_real_contacts")
    extra = set(cats) - SCHEMA_TYPES
    if extra:
        print("INFO 待群确认类别命名（与 schema 预留枚举不一致）:", "、".join(sorted(extra)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
