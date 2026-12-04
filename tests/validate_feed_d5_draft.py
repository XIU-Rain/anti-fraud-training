# -*- coding: utf-8 -*-
"""B 线 D5 信息流样本自查（只读校验，D2 原文恢复版）。

运行：python tests/validate_feed_d5_draft.py
口径：regression.md 第四节抽查记录（安全4/诈骗4/边界2，真假1:1边界缓冲）。
text 与 risk_signals 逐字来自 docs/D2-B_内容交付.md 表1/表2（2026-12-04 恢复）；
本脚本只证明结构与计数正确，不证明内容正确；正式入库仍待三方确认。
"""
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LEGAL = {
    "transfer", "code", "urgency", "off_platform",
    "link", "impersonation", "high_return", "screen_share",
}
SAFE_TYPES = {"正常服务", "真实安全"}
EXPECTED_COUNTS = {"正常服务": 3, "真实安全": 1, "诈骗": 4, "边界": 2}


def main() -> int:
    payload = json.loads((ROOT / "data" / "feed_samples_d5_draft.json").read_text(encoding="utf-8"))
    assert payload.get("status") == "draft_pending_confirmation", "必须标明草稿待确认"
    samples = payload["samples"]
    assert [s["id"] for s in samples] == [f"m{i:02d}" for i in range(1, 11)], "id 须为 m01–m10"

    counts = {}
    for s in samples:
        assert set(s) == {"id", "type", "text", "basis", "risk_signals", "source_status"}, s["id"]
        assert s["source_status"] == "fictional_training_example", s["id"]
        assert s["text"].strip() and s["basis"].strip(), s["id"]
        assert set(s["risk_signals"]) <= LEGAL, s["id"]
        if s["type"] in SAFE_TYPES:
            assert s["risk_signals"] == [], (s["id"], "安全样本须空标签")
        else:
            assert s["risk_signals"], (s["id"], "诈骗/边界样本须有可识别信号")
        counts[s["type"]] = counts.get(s["type"], 0) + 1
    assert counts == EXPECTED_COUNTS, counts

    text = json.dumps(samples, ensure_ascii=False)
    assert not re.search(r"https?://|www\.", text), "不得出现真实链接"
    assert not re.findall(r"(?<!\d)(1[3-9]\d{9}|0\d{2,3}-?\d{7,8})(?!\d)", text), "不得出现真实电话"
    assert not re.search(r"\d{12,}", text), "不得出现卡号类长数字"

    print("OK feed_d5_draft samples=10 counts=3/1/4/2 legal_ids safe_empty no_real_contacts status=draft")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
