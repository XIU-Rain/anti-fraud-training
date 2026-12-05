# -*- coding: utf-8 -*-
"""事实清单校验（D6-B）。

把 docs/facts.md 里「数据/代码类」声称值与 develop 实际文件逐项比对，
PPT 与答辩引用数字前先跑这个，防止口径漂移。

核验范围：
- 数据类：场景线/骗局类型/标签数/Gold 条数与构成/知识卡/信息流/轮次上限
- 代码类：评分满分与四维权重、危险操作封顶（core/analysis.py）
- 转述类（105 passed、7 页、演示分数）出处为 D5 日报，本脚本不复核，单列
- 待人工确认类（内测人数、满意度）单列，不计入通过/失败

运行（仓库根目录）：
    python tests/validate_facts.py
存在 FAIL 时退出码 1。纯标准库，不联网。
"""

import json
import re
import sys
from collections import Counter
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
FACTS_PATH = REPO_ROOT / "docs" / "facts.md"


def load_json(rel):
    return json.loads((REPO_ROOT / rel).read_text(encoding="utf-8"))


def load_jsonl(rel):
    rows = []
    for line in (REPO_ROOT / rel).read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line:
            rows.append(json.loads(line))
    return rows


def parse_facts_table(text):
    """解析 facts.md 的三列表格：事实项 | 声称值 | 出处。"""
    rows = []
    for line in text.splitlines():
        line = line.strip()
        if not line.startswith("|"):
            continue
        cells = [c.strip() for c in line.strip("|").split("|")]
        if len(cells) != 3:
            continue
        if cells[0] in ("事实项",) or set(cells[0]) <= {"-", ":", " "}:
            continue
        rows.append(cells)
    return rows


def ints_in(text):
    return [int(n) for n in re.findall(r"\d+", text)]


def build_actuals():
    """从 develop 实际文件计算真值。"""
    sys.path.insert(0, str(REPO_ROOT))
    from core.judge import VALID_LABELS
    from core.analysis import MAX_SCORES, DANGER_CAP

    scenarios = load_json("data/scenarios.json")["scenarios"]
    gold = load_jsonl("tests/gold.jsonl")
    knowledge = load_json("data/knowledge.json")
    cards = knowledge if isinstance(knowledge, list) else knowledge["cards"]
    feed = load_json("data/feed_samples_d5_draft.json")["samples"]

    gold_cat = Counter(g["category"] for g in gold)
    card_cat = Counter(c["category"] for c in cards)
    feed_safe = sum(1 for f in feed if f["type"] in ("正常服务", "真实安全"))
    feed_scam = sum(1 for f in feed if f["type"] == "诈骗")
    feed_bound = sum(1 for f in feed if f["type"] == "边界")
    turns_basic = sorted({s["max_turns"] for s in scenarios if s["difficulty"] == "basic"})
    turns_adv = sorted({s["max_turns"] for s in scenarios if s["difficulty"] == "advanced"})
    db_text = (REPO_ROOT / "core" / "db.py").read_text(encoding="utf-8")
    status_ok = all(f"'{s}'" in db_text for s in ("pending", "completed", "failed"))

    simple = {
        "场景线条数": len(scenarios),
        "骗局类型数": len({s["scam_type"] for s in scenarios}),
        "合法标签ID数": len(VALID_LABELS),
        "Gold标注条数": len(gold),
        "知识卡数量": len(cards),
        "评分满分": sum(MAX_SCORES.values()),
        "风险识别": MAX_SCORES["risk_recognition"],
        "安全应对": MAX_SCORES["safety_decision"],
        "响应效率": MAX_SCORES["efficiency"],
        "场景完成": MAX_SCORES["completion"],
        "危险操作封顶": DANGER_CAP,
        "分析状态": 3 if status_ok else -1,
        "信息流条数": len(feed),
    }
    composite = {
        "Gold构成": [gold_cat.get("safe", 0), gold_cat.get("danger", 0), gold_cat.get("boundary", 0)],
        "知识卡类别": [len(card_cat), 2 if all(v == 2 for v in card_cat.values()) else -1],
        "信息流比例": [feed_safe, feed_scam, feed_bound],
        "轮次上限": (turns_basic + turns_adv) if len(turns_basic) == 1 and len(turns_adv) == 1 else [-1, -1],
    }
    return simple, composite


def main():
    if hasattr(sys.stdout, "reconfigure"):
        try:
            sys.stdout.reconfigure(encoding="utf-8")
        except Exception:
            pass

    if not FACTS_PATH.is_file():
        print(f"[FAIL] 缺少 {FACTS_PATH}")
        return 1

    rows = parse_facts_table(FACTS_PATH.read_text(encoding="utf-8"))
    simple, composite = build_actuals()

    ok = fail = reported = pending = 0
    print("== 事实清单校验（docs/facts.md vs develop 实际文件）==")
    for item, claim, source in rows:
        if "待人工确认" in claim:
            pending += 1
            print(f"[待确认] {item}: {claim}（{source}）")
            continue
        if "本脚本不复核" in source or "reset_demo" in source:
            reported += 1
            print(f"[转述] {item}: {claim}（出处：{source}）")
            continue
        if item in simple:
            nums = ints_in(claim)
            actual = simple[item]
            good = len(nums) == 1 and nums[0] == actual
            detail = f"声称 {claim} / 实际 {actual}"
        elif item in composite:
            nums = ints_in(claim)
            actual = composite[item]
            good = nums == actual
            detail = f"声称 {nums} / 实际 {actual}"
        else:
            fail += 1
            print(f"[FAIL] {item}: 校验脚本未覆盖该事实项，请补充检查逻辑")
            continue
        if good:
            ok += 1
            print(f"[OK] {item}: {detail}")
        else:
            fail += 1
            print(f"[FAIL] {item}: {detail}")

    print(f"\n汇总: OK {ok} / FAIL {fail} / 转述 {reported} / 待人工确认 {pending}")
    if fail:
        print("结论: 存在不一致，先修 facts.md 或数据再引用")
        return 1
    print("结论: 数据/代码类声称值与 develop 一致；转述项以 D5 日报为准，待确认项不得写成已完成")
    return 0


if __name__ == "__main__":
    sys.exit(main())
