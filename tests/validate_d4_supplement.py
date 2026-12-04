"""校验 D4 内容补充草案（pending_team_confirmation）的结构合规性。

草案不是公共数据：本脚本只检查字段、标签、severity、轮次与场景对账；
证据措辞与当前 scenarios.json 的逐字一致性作为信息项输出（草案引用 D2 对话线），
待三方确认后再统一证据落点。结构不合规才判 FAIL。
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from core.judge import VALID_LABELS, VALID_SEVERITIES  # noqa: E402

SUPPLEMENT_PATH = ROOT / "data" / "scenarios_d4_supplement.json"
SCENARIOS_PATH = ROOT / "data" / "scenarios.json"
SCHEMA_PATH = ROOT / "data" / "scenarios.schema.json"
SOURCE_STATUS = {"verified_public", "fictional_training_example", "pending_verification"}


def validate() -> tuple[int, int, int]:
    draft = json.loads(SUPPLEMENT_PATH.read_text(encoding="utf-8"))
    if draft.get("status") != "pending_team_confirmation":
        raise ValueError("草案 status 必须是 pending_team_confirmation，未确认前不得并入公共数据")
    rows = draft.get("scenarios")
    if not isinstance(rows, list) or len(rows) != 6:
        raise ValueError("草案必须含 6 条场景")
    current = {row["id"]: row for row in json.loads(SCENARIOS_PATH.read_text(encoding="utf-8"))["scenarios"]}
    schema = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))
    scam_enum = set(schema["properties"]["scam_type"]["enum"])
    if {row["id"] for row in rows} != set(current):
        raise ValueError("草案场景 ID 与公共 scenarios.json 不一致")

    total_flags = 0
    traceable = 0
    for row in rows:
        sid = row["id"]
        base = current[sid]
        if row["scam_type"] not in scam_enum:
            raise ValueError(f"{sid} scam_type 不在 schema 枚举：{row['scam_type']}")
        if row["scam_type"] != base["scam_type"]:
            raise ValueError(f"{sid} scam_type 与公共场景不一致")
        if row["max_turns"] != base["max_turns"]:
            raise ValueError(f"{sid} max_turns 与公共场景不一致")
        if row.get("source_status") not in SOURCE_STATUS:
            raise ValueError(f"{sid} source_status 非法")
        flags = row["red_flags_structured"]
        if not isinstance(flags, list) or not flags:
            raise ValueError(f"{sid} red_flags_structured 必须是非空数组")
        labels = set()
        sources = [base["opening"]] + [stage["text"] for stage in base["stages"]]
        for flag in flags:
            if set(flag) != {"label", "evidence", "severity"}:
                raise ValueError(f"{sid} red_flags_structured 条目字段必须恰为 label/evidence/severity")
            if flag["label"] not in VALID_LABELS:
                raise ValueError(f"{sid} 非法标签：{flag['label']}")
            if flag["severity"] not in VALID_SEVERITIES:
                raise ValueError(f"{sid} severity 必须是 low/medium/high：{flag['severity']}")
            if not isinstance(flag["evidence"], str) or not flag["evidence"].strip():
                raise ValueError(f"{sid} evidence 必须是非空字符串")
            labels.add(flag["label"])
            total_flags += 1
            if any(flag["evidence"] in src for src in sources):
                traceable += 1
        if set(row["expected_signals"]) != labels:
            raise ValueError(f"{sid} expected_signals 与 red_flags_structured 标签集合不一致")
        if not set(row["expected_signals"]).issubset(set(base["expected_signals"]) | labels):
            raise ValueError(f"{sid} expected_signals 超出公共场景与草案标签范围")
        for required_text in ("这是模拟训练", "学校保卫处", "96110"):
            if required_text not in row["debrief"]:
                raise ValueError(f"{sid} debrief 缺少：{required_text}")
    return len(rows), total_flags, traceable


def main() -> int:
    try:
        count, flags, traceable = validate()
    except (OSError, ValueError, KeyError, json.JSONDecodeError) as exc:
        print(f"FAIL {exc}")
        return 1
    print(f"OK supplement=draft status=pending_team_confirmation scenarios={count} structured_flags={flags}")
    print(f"INFO evidence_in_current_scenarios={traceable}/{flags}（其余引用D2对话线原句，待三方确认证据落点）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
