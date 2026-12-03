"""校验 tests/gold.jsonl 的结构、数量、标签和场景对账关系。"""

from __future__ import annotations

import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from core.judge import VALID_LABELS  # noqa: E402

GOLD_PATH = ROOT / "tests" / "gold.jsonl"
SCENARIOS_PATH = ROOT / "data" / "scenarios.json"
REQUIRED = {"id", "category", "text", "expected_labels"}
EXPECTED_COUNTS = {"safe": 10, "danger": 5, "boundary": 5}


def load_gold(path: Path = GOLD_PATH) -> list[dict]:
    rows: list[dict] = []
    for line_number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        if not line.strip():
            continue
        try:
            row = json.loads(line)
        except json.JSONDecodeError as exc:
            raise ValueError(f"第 {line_number} 行不是合法 JSON：{exc.msg}") from exc
        if not isinstance(row, dict):
            raise ValueError(f"第 {line_number} 行必须是 JSON 对象")
        rows.append(row)
    return rows


def validate_gold(rows: list[dict]) -> None:
    if len(rows) != 20:
        raise ValueError(f"gold 必须有 20 条，实际 {len(rows)} 条")
    counts = Counter(row.get("category") for row in rows)
    if counts != Counter(EXPECTED_COUNTS):
        raise ValueError(f"分类数量应为 {EXPECTED_COUNTS}，实际 {dict(counts)}")
    scenarios = json.loads(SCENARIOS_PATH.read_text(encoding="utf-8"))["scenarios"]
    by_id = {scenario["id"]: scenario for scenario in scenarios}
    seen: set[str] = set()
    for row in rows:
        rid = row.get("id")
        if not isinstance(rid, str) or not rid.strip():
            raise ValueError("存在空 id")
        if rid in seen:
            raise ValueError(f"id 重复：{rid}")
        seen.add(rid)
        missing = REQUIRED - row.keys()
        if missing:
            raise ValueError(f"{rid} 缺字段：{sorted(missing)}")
        if not isinstance(row["text"], str) or not row["text"].strip():
            raise ValueError(f"{rid} 的 text 必须是非空字符串")
        labels = row["expected_labels"]
        if not isinstance(labels, list) or any(label not in VALID_LABELS for label in labels):
            raise ValueError(f"{rid} 含非法 expected_labels：{labels!r}")
        if len(set(labels)) != len(labels):
            raise ValueError(f"{rid} 的 expected_labels 重复")
        if row["category"] == "safe" and labels:
            raise ValueError(f"{rid} 是 safe，expected_labels 必须为 []")
        if row["category"] == "danger" and not labels:
            raise ValueError(f"{rid} 是 danger，expected_labels 不能为空")
        evidence = row.get("expected_evidence")
        if evidence is not None and (not isinstance(evidence, str) or evidence not in row["text"]):
            raise ValueError(f"{rid} 的 expected_evidence 不是 text 原文片段")
        scenario_id = row.get("scenario_id")
        if scenario_id is not None:
            if scenario_id not in by_id:
                raise ValueError(f"{rid} 引用了不存在的场景：{scenario_id}")
            expected = set(by_id[scenario_id]["expected_signals"])
            if not set(labels).issubset(expected):
                raise ValueError(f"{rid} 的标签不在 {scenario_id} 的 expected_signals 内")


def main() -> int:
    try:
        rows = load_gold()
        validate_gold(rows)
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        print(f"FAIL {exc}")
        return 1
    print(f"OK gold=20 categories={EXPECTED_COUNTS} unique_ids=20")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
