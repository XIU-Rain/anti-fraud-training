"""20 条 Gold 回归（真实模型层）。

逐条调 Judge，记录：
    line_id / input_summary / judge_output / expected_labels /
    matched_labels / missing_labels / extra_labels / status / elapsed

结果写 `docs/regression_result.json`（已被 .gitignore 忽略；PR 只贴脱敏摘要）。
标签一致率低于 80% 时逐条列证据与原因，并以退出码 1 结束。

三种模式（规则 / Mock / 真实）由 scripts/run_regression.py 统一调度，本脚本只负责“真实模型”这一层。

用法：
    python tests/regression_gold.py                # 需要 .env 里有三个变量
    python tests/regression_gold.py --dry-run      # 只检查数据与配置，不调模型
    python tests/regression_gold.py --limit 5 --out docs/regression_result.json
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from core.judge import (  # noqa: E402
    DEFAULT_MAX_TOKENS,
    DEFAULT_TEMPERATURE,
    REQUIRED_ENV_VARS,
    JudgeError,
    build_system_prompt,
    judge_message,
)

DEFAULT_GOLD = ROOT / "tests" / "gold.jsonl"
DEFAULT_OUT = ROOT / "docs" / "regression_result.json"
CONSISTENCY_THRESHOLD = 0.80
INPUT_SUMMARY_CHARS = 60


class Record(dict):
    """一条回归记录。"""


def load_gold(path: Path) -> list[dict[str, Any]]:
    if not path.exists():
        raise FileNotFoundError(f"找不到 Gold 文件：{path}")
    lines: list[dict[str, Any]] = []
    for number, raw in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        raw = raw.strip()
        if not raw:
            continue
        try:
            item = json.loads(raw)
        except json.JSONDecodeError as exc:
            raise ValueError(f"{path.name} 第 {number} 行不是合法 JSON：{exc.msg}") from exc
        if not isinstance(item, dict) or not isinstance(item.get("text"), str) or not item["text"].strip():
            raise ValueError(f"{path.name} 第 {number} 行缺少 text")
        if not isinstance(item.get("expected_labels"), list):
            raise ValueError(f"{path.name} 第 {number} 行缺少 expected_labels 数组")
        item.setdefault("message_id", f"gold-{number:03d}")
        lines.append(item)
    return lines


def summarize(item: dict[str, Any]) -> str:
    text = item.get("text", "")
    return text if len(text) <= INPUT_SUMMARY_CHARS else text[:INPUT_SUMMARY_CHARS] + "…"


def label_stats(expected: list[str], predicted: list[str]) -> tuple[list[str], list[str], list[str]]:
    expected_set = {str(x) for x in expected}
    predicted_set = {str(x) for x in predicted}
    matched = sorted(expected_set & predicted_set)
    missing = sorted(expected_set - predicted_set)
    extra = sorted(predicted_set - expected_set)
    return matched, missing, extra


def percentile(values: list[float], ratio: float = 0.95) -> float:
    """最近秩法（nearest-rank）：n=1 就是它本身，n=100 取第 95 个。"""
    if not values:
        return 0.0
    ordered = sorted(values)
    import math

    index = max(1, math.ceil(ratio * len(ordered))) - 1
    return round(ordered[min(index, len(ordered) - 1)], 1)


def run(args: argparse.Namespace) -> int:
    gold_path = Path(args.gold)
    out_path = Path(args.out)

    try:
        gold = load_gold(gold_path)
    except (OSError, ValueError) as exc:
        print(f"[不通过] {exc}")
        return 2

    if args.limit is not None:
        gold = gold[: max(0, args.limit)]
    if not gold:
        print("[不通过] 没有可回归的 Gold 条目")
        return 2

    missing_env = [name for name in REQUIRED_ENV_VARS if not os.getenv(name)]
    if args.dry_run:
        print(f"模式：真实模型（dry-run，不调模型）")
        print(f"Gold：{gold_path}（{len(gold)} 条）")
        print(f"system prompt：{len(build_system_prompt())} 字符")
        print("环境变量：" + ("齐全" if not missing_env else f"缺少 {', '.join(missing_env)}"))
        print(f"将写入：{out_path}")
        return 0
    if missing_env:
        print(f"[不通过] 缺少环境变量：{', '.join(missing_env)}")
        print("最小修复：复制 .env.example 为 .env，填好 LLM_API_KEY / LLM_BASE_URL / LLM_MODEL。")
        return 2

    system_prompt = build_system_prompt()
    model = os.getenv("LLM_MODEL", "")
    records: list[Record] = []
    started = datetime.now(timezone.utc).astimezone()

    for index, item in enumerate(gold, start=1):
        line_id = str(item.get("message_id"))
        expected = [str(x) for x in item.get("expected_labels", [])]
        begin = time.perf_counter()
        record = Record(
            line_id=line_id,
            input_summary=summarize(item),
            judge_output=None,
            expected_labels=expected,
            matched_labels=[],
            missing_labels=[],
            extra_labels=[],
            status="error",
            elapsed=0.0,
        )
        try:
            result, raw = judge_message(
                line_id,
                item["text"],
                system_prompt=system_prompt,
                temperature=DEFAULT_TEMPERATURE,
                max_tokens=DEFAULT_MAX_TOKENS,
                json_mode=True,
                return_raw=True,
            )
            record["judge_output"] = result
            record["raw_output"] = raw
            predicted = [str(x) for x in result.get("label", [])]
            matched, missing, extra = label_stats(expected, predicted)
            record.update(
                matched_labels=matched,
                missing_labels=missing,
                extra_labels=extra,
                status="ok" if not missing and not extra else "mismatch",
            )
            print(
                f"[{index:02d}/{len(gold)}] {line_id}: {record['status']}"
                f"（期望 {expected or '[]'} / 模型 {predicted or '[]'}）"
            )
        except JudgeError as exc:
            record["error"] = str(exc)
            record["status"] = "error"
            print(f"[{index:02d}/{len(gold)}] {line_id}: error -> {exc}")
        except Exception as exc:  # noqa: BLE001 - 意外异常也要落记录，不能静默
            record["error"] = f"{type(exc).__name__}: {exc}"
            record["status"] = "crash"
            print(f"[{index:02d}/{len(gold)}] {line_id}: crash -> {exc}")
        record["elapsed"] = round((time.perf_counter() - begin) * 1000, 1)
        records.append(record)

    total = len(records)
    ok = sum(1 for r in records if r["status"] == "ok")
    mismatch = sum(1 for r in records if r["status"] == "mismatch")
    errors = sum(1 for r in records if r["status"] in ("error", "crash"))
    exact_rate = round(ok / total, 4) if total else 0.0

    matched_total = sum(len(r["matched_labels"]) for r in records)
    missing_total = sum(len(r["missing_labels"]) for r in records)
    extra_total = sum(len(r["extra_labels"]) for r in records)
    denominator = matched_total + missing_total + extra_total
    micro_accuracy = round(matched_total / denominator, 4) if denominator else 1.0

    per_label: dict[str, dict[str, int]] = {}
    for record in records:
        for label in record["expected_labels"]:
            per_label.setdefault(label, {"expected": 0, "matched": 0, "missing": 0})
            per_label[label]["expected"] += 1
            if label in record["matched_labels"]:
                per_label[label]["matched"] += 1
            else:
                per_label[label]["missing"] += 1
        for label in record["extra_labels"]:
            per_label.setdefault(label, {"expected": 0, "matched": 0, "missing": 0, "extra": 0})
            per_label[label]["extra"] = per_label[label].get("extra", 0) + 1
    weak_labels = {
        label: stats
        for label, stats in per_label.items()
        if stats["expected"] and stats["matched"] / stats["expected"] < CONSISTENCY_THRESHOLD
    }

    summary = {
        "mode": "real",
        "model": model,
        "generated_at": started.isoformat(timespec="seconds"),
        "gold_path": str(gold_path.relative_to(ROOT)) if gold_path.is_relative_to(ROOT) else str(gold_path),
        "total": total,
        "ok": ok,
        "mismatch": mismatch,
        "error": errors,
        "exact_rate": exact_rate,
        "threshold": CONSISTENCY_THRESHOLD,
        "label_matched": matched_total,
        "label_missing": missing_total,
        "label_extra": extra_total,
        "micro_accuracy": micro_accuracy,
        "p95_elapsed_ms": percentile([r["elapsed"] for r in records]),
        "per_label": per_label,
        "weak_labels": weak_labels,
        "passed": exact_rate >= CONSISTENCY_THRESHOLD and errors == 0,
    }

    payload = {
        "schema_version": 1,
        "summary": summary,
        "records": records,
    }
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    print("\n=== 真实模型回归 ===")
    print(f"模型：{model or '（未知）'}；共 {total} 条")
    print(f"完全一致：{ok}；不一致：{mismatch}；异常：{errors}")
    print(f"标签级命中：{matched_total}；缺失：{missing_total}；误标：{extra_total}；micro 一致率：{micro_accuracy:.1%}")
    print(f"条目一致率：{exact_rate:.1%}（阈值 {CONSISTENCY_THRESHOLD:.0%}）；P95 耗时：{summary['p95_elapsed_ms']} ms")
    print(f"记录已写入：{out_path}")

    if weak_labels:
        print("\n低于阈值 80% 的标签（逐条证据与原因）：")
        for label, stats in sorted(weak_labels.items()):
            rate = stats["matched"] / stats["expected"]
            print(f"  - {label}: {stats['matched']}/{stats['expected']} = {rate:.0%}")
            for record in records:
                if label in record["missing_labels"]:
                    print(f"      · {record['line_id']} 期望含 {label} 但未命中；输入：{record['input_summary']}")
        print("  原因排查：先看 docs/regression_result.json 里这些行的 raw_output，再决定是改提示词还是补 Gold 标注。")

    if not summary["passed"]:
        print("\n结论：未通过（一致率 <80% 或存在异常）。不得写成稳定通过。")
        return 1
    print("\n结论：通过。")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="20 条 Gold 回归（真实模型层）")
    parser.add_argument("--gold", default=str(DEFAULT_GOLD), help="Gold 文件（默认 tests/gold.jsonl）")
    parser.add_argument("--out", default=str(DEFAULT_OUT), help="结果文件（默认 docs/regression_result.json）")
    parser.add_argument("--limit", type=int, default=None, help="只跑前 N 条（调试用）")
    parser.add_argument("--dry-run", action="store_true", help="只检查数据、配置与提示词，不调模型")
    args = parser.parse_args(argv)
    return run(args)


if __name__ == "__main__":
    raise SystemExit(main())
