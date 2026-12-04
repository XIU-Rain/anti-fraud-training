"""按 Draft 2020-12 schema 和项目约束校验六条 D3 场景。"""

from __future__ import annotations

import json
from pathlib import Path

import jsonschema

ROOT = Path(__file__).resolve().parents[1]
DATA_PATH = ROOT / "data" / "scenarios.json"
SCHEMA_PATH = ROOT / "data" / "scenarios.schema.json"
EXPECTED_IDS = {
    "refund_basic_01",
    "refund_advanced_01",
    "brush_basic_01",
    "brush_advanced_01",
    "teacher_basic_01",
    "teacher_advanced_01",
}


def load_and_validate() -> list[dict]:
    schema = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))
    container = json.loads(DATA_PATH.read_text(encoding="utf-8"))
    jsonschema.Draft202012Validator.check_schema(schema)
    validator = jsonschema.Draft202012Validator(schema)

    if not isinstance(container, dict) or container.get("schema_version") != 2:
        raise ValueError("容器必须是对象且 schema_version=2")
    scenarios = container.get("scenarios")
    if not isinstance(scenarios, list):
        raise ValueError("容器 scenarios 必须是数组")
    ids = [row.get("id") for row in scenarios if isinstance(row, dict)]
    if len(ids) != len(set(ids)):
        raise ValueError("场景 id 重复")
    if set(ids) != EXPECTED_IDS:
        raise ValueError(f"六条场景 ID 不完整或含未知项：{sorted(set(ids) ^ EXPECTED_IDS)}")

    for scenario in scenarios:
        sid = scenario.get("id", "<unknown>")
        errors = sorted(validator.iter_errors(scenario), key=lambda err: list(err.absolute_path))
        if errors:
            details = "; ".join(f"{'/'.join(map(str, e.absolute_path))}: {e.message}" for e in errors)
            raise ValueError(f"{sid} schema 校验失败：{details}")

        stages = scenario["stages"]
        numbers = [stage["current_stage"] for stage in stages]
        if numbers != list(range(1, len(stages) + 1)):
            raise ValueError(f"{sid} 的 current_stage 必须从 1 连续递增")

        opening = scenario["opening"]
        stage_texts = [stage["text"] for stage in stages]
        red_labels = {flag["label"] for flag in scenario["red_flags"]}
        expected_labels = set(scenario["expected_signals"])
        if red_labels != expected_labels:
            raise ValueError(f"{sid} 的 red_flags 与 expected_signals 标签集合不一致")

        for flag in scenario["red_flags"]:
            label = flag["label"]
            evidence = flag["evidence"]
            in_opening = evidence in opening
            matching_stages = [stage for stage in stages if evidence in stage["text"]]
            if not in_opening and not matching_stages:
                raise ValueError(f"{sid} 的 evidence 不在 opening/stages.text 原文中：{evidence}")
            allowed_in_opening = bool(stages and label in stages[0]["allowed_signals"])
            allowed_in_stage = any(label in stage["allowed_signals"] for stage in matching_stages)
            if not ((in_opening and allowed_in_opening) or allowed_in_stage):
                raise ValueError(f"{sid} 的证据落点未允许标签 {label}：{evidence}")

        union_allowed = {label for stage in stages for label in stage["allowed_signals"]}
        if not expected_labels.issubset(union_allowed):
            raise ValueError(f"{sid} 的 expected_signals 超出阶段 allowed_signals")
        debrief = scenario["debrief"]
        for required_text in ("这是模拟训练", "学校保卫处", "96110"):
            if required_text not in debrief:
                raise ValueError(f"{sid} 的 debrief 缺少：{required_text}")
        for text in [opening, *stage_texts]:
            if "http://" in text or "https://" in text:
                raise ValueError(f"{sid} 含真实链接，必须使用【虚构占位】")

    return scenarios


def main() -> int:
    try:
        scenarios = load_and_validate()
    except (OSError, ValueError, json.JSONDecodeError, jsonschema.SchemaError) as exc:
        print(f"FAIL {exc}")
        return 1
    flags = sum(len(row["red_flags"]) for row in scenarios)
    print(f"OK schema=draft2020-12 scenarios={len(scenarios)} red_flags={flags} evidence=traceable")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
