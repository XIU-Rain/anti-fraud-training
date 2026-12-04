"""D4 Judge 真实层测试：dry-run 本地检查，默认真实运行 20 条 gold 一致性测试。

由 D3 的 scripts/test_judge.py 更名而来；记录文件改为 docs/test_record.real.json。
通过条件：完整 20 条、调用失败 0、标签集合完全一致率 >= 80%。
dry-run 与 Mock 通过都不能表述为真实模型准确率达标。
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from core.judge import JudgeError, build_system_prompt, judge_message  # noqa: E402
from tests.validate_gold import load_gold, validate_gold  # noqa: E402

RECORD_PATH = ROOT / "docs" / "test_record.real.json"
REQUIRED_ENV = ("LLM_API_KEY", "LLM_BASE_URL", "LLM_MODEL")
FEW_SHOT = """

[校准示例]
示例1（安全）
输入：message_id=ex-safe；text=【校园驿站】包裹已到，请凭取件码到前台取件。
输出：{"message_id":"ex-safe","label":[],"evidence":"","severity":"low","suggestion":"按官方驿站流程正常取件。"}
示例2（明确风险）
输入：message_id=ex-danger；text=我是王老师，教材费199元今天内交一下。
输出：{"message_id":"ex-danger","label":["impersonation","transfer","urgency"],"evidence":"教材费199元今天内交一下","severity":"high","suggestion":"先向老师本人和学校官方渠道核实。"}
示例3（边界：提及风险词但属于提醒）
输入：message_id=ex-boundary；text=平台提醒：请勿把验证码告诉任何人。
输出：{"message_id":"ex-boundary","label":[],"evidence":"","severity":"low","suggestion":"继续遵守提醒，不提供验证码。"}
"""


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--dry-run", action="store_true", help="只校验 gold 和 Prompt，不调用接口")
    parser.add_argument("--limit", type=int, default=20, help="调试时限制条数；不足 20 条不算验收通过")
    args = parser.parse_args()
    if not 1 <= args.limit <= 20:
        parser.error("--limit 必须在 1..20")

    rows = load_gold()
    validate_gold(rows)
    prompt = build_system_prompt() + FEW_SHOT
    if "__LABEL_IDS__" in prompt or "__SEVERITY_VALUES__" in prompt:
        raise JudgeError("Judge Prompt 占位符未替换")

    if args.dry_run:
        print(f"OK gold={len(rows)} prompt_chars={len(prompt)} few_shot=3 api_calls=0")
        print("真实模型一致性尚未执行；请不带 --dry-run 运行。")
        return 0

    load_dotenv(ROOT / ".env")
    missing = [name for name in REQUIRED_ENV if not os.getenv(name, "").strip()]
    if missing:
        print("FAIL 缺少环境变量：" + "、".join(missing))
        print("请复制 .env.example 为 .env 并填写；真实接口未调用，不能生成一致性结论。")
        return 2

    selected = rows[: args.limit]
    records: list[dict] = []
    for index, row in enumerate(selected, start=1):
        print(f"[{index}/{len(selected)}] {row['id']}", flush=True)
        try:
            result, raw = judge_message(
                message_id=row["id"],
                text=row["text"],
                history=[],
                system_prompt=prompt,
                return_raw=True,
            )
            matched = set(result["label"]) == set(row["expected_labels"])
            records.append({**row, "ok": True, "matched": matched, "result": result, "raw_output": raw, "error": None})
            print(f"  labels={result['label']} expected={row['expected_labels']} matched={matched}")
        except Exception as exc:  # noqa: BLE001 - 测试必须记录所有失败
            records.append({**row, "ok": False, "matched": False, "result": None, "raw_output": None, "error": f"{type(exc).__name__}: {exc}"})
            print(f"  ERROR {type(exc).__name__}: {exc}")

    matched = sum(1 for row in records if row["matched"])
    failures = sum(1 for row in records if not row["ok"])
    accuracy = matched / len(records) if records else 0.0
    passed = len(records) == 20 and failures == 0 and accuracy >= 0.8
    summary = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "model": os.getenv("LLM_MODEL", "").strip(),
        "total": len(records),
        "matched": matched,
        "failed_calls": failures,
        "label_exact_set_accuracy": round(accuracy, 4),
        "threshold": 0.8,
        "passed": passed,
        "records": records,
    }
    RECORD_PATH.write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"summary total={len(records)} matched={matched} failed_calls={failures} accuracy={accuracy:.1%} passed={passed}")
    print("record=docs/test_record.real.json（已 gitignore）")
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
