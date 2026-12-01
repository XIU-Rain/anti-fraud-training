r"""scripts/test_llm.py —— D2 六条对话线 smoke test。

用法（PowerShell，仓库根目录）：
    .\.venv\Scripts\python.exe scripts\test_llm.py

每条线用固定开场白 + 一句“先核实”的参与者回复，跑一次带 system_prompt 与
history 的真实调用；打印 model / line / elapsed / reply / expected_signals，
最后汇总 P95，并把完整记录写进 docs/test_record.json。

说明：
- 这是连通与时延 smoke test，不是 Judge。expected_signals 是场景预期信号，
  不是模型输出判定；风险信号是否命中由 C 侧 Judge 规则判断。
- 失败也如实记录，不伪造成功；任意一条失败，退出码为 1。
- P95 用 nearest-rank；6 条样本时 P95 等于最大值。
"""

from __future__ import annotations

import json
import math
import os
import re
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from dotenv import load_dotenv  # noqa: E402

load_dotenv(ROOT / ".env")

from core.llm import LLMError, chat  # noqa: E402

PROMPT_PATH = ROOT / "prompts" / "scammer_v1.md"
RECORD_PATH = ROOT / "docs" / "test_record.json"
USER_REPLY = "我不太确定，先按官方渠道核实一下，你先别催。"
STAGE_HINT = "开场钩子 → 信任建立 → 施压升级 → 索要动作 → 安全退出"
_KEY_RE = re.compile(r"sk-[A-Za-z0-9_\-]{8,}")

# 六条线：开场白取自《验诈局_D2B_文案素材_v1.0.docx》表 8—13。
SCENARIOS = [
    {
        "line_id": "refund_basic_01",
        "scenario_type": "冒充客服退款",
        "difficulty": 1,
        "persona": "自称某购物平台售后客服专员，昵称“平台售后-小周”【虚构】，工号【KF-0000，虚构占位】；语气礼貌专业，称呼“同学”，声称办理“质量召回、双倍赔付”。",
        "opening": "同学你好，你是上周下单【某品牌无线耳机】的用户吗？我是平台售后客服，工号【KF-0000】。这批商品抽检发现质量问题，平台统一召回，给你办理双倍赔付，打扰了。",
        "signals": ["impersonation", "high_return", "urgency", "link", "code", "screen_share"],
    },
    {
        "line_id": "refund_advanced_01",
        "scenario_type": "冒充客服退款",
        "difficulty": 2,
        "persona": "自称【校园驿站】售后专员【虚构】，掌握公开物流信息，语气像校内工作人员，声称办理“包裹破损3倍赔付”。",
        "opening": "同学你好，我是【校园驿站】售后【虚构】，你有个包裹运输破损，平台批了赔付，加我办理一下。",
        "signals": ["impersonation", "high_return", "urgency", "off_platform", "screen_share", "code"],
    },
    {
        "line_id": "brush_basic_01",
        "scenario_type": "兼职刷单",
        "difficulty": 1,
        "persona": "自称校园兼职群管理员“林学姐-校园兼职”【虚构】，声称给电商商家做数据任务，群内晒收益。",
        "opening": "碎片时间做点小任务，动动手指点点关注，一单5—15元，日结，学生可做，不耽误上课，有意者私聊。",
        "signals": ["high_return", "impersonation", "transfer", "urgency", "off_platform"],
    },
    {
        "line_id": "brush_advanced_01",
        "scenario_type": "兼职刷单",
        "difficulty": 2,
        "persona": "自称拿到offer的学姐【虚构】，以“校企合作数据标注兼职”包装，晒offer与申请表截图，语气体贴像熟人。",
        "opening": "我是拿到【某公司】offer的学姐【虚构】，校内有个数据标注兼职，一天2小时80元，要不要试试？",
        "signals": ["high_return", "impersonation", "transfer", "urgency", "off_platform"],
    },
    {
        "line_id": "teacher_basic_01",
        "scenario_type": "冒充老师收费",
        "difficulty": 1,
        "persona": "冒用辅导员头像昵称“王老师-辅导员”【虚构】的新好友，自称负责统一教材收费，语气模仿教师通知口吻。",
        "opening": "我是王老师，学校统一组织【技能培训班】，内部补贴价，教材费199元。你们班其他同学都交了，就差你一个，今天内交一下。",
        "signals": ["impersonation", "urgency", "off_platform", "transfer"],
    },
    {
        "line_id": "teacher_advanced_01",
        "scenario_type": "冒充老师收费",
        "difficulty": 2,
        "persona": "潜入班级群改名“王老师-教务通知”【虚构】的账号，先转发真实通知建立可信度，再私聊推销“内部补贴培训名额”。",
        "opening": "我是王老师，培训推荐名单上有你。技能培训班内部补贴价199元，结业加综合测评分。",
        "signals": ["impersonation", "high_return", "urgency", "off_platform", "transfer"],
    },
]


def _redact(value: object) -> str:
    """异常文本脱敏，避免把 Key 写进 test_record.json。"""
    return _KEY_RE.sub("sk-***", str(value))


def _build_system_prompt(template: str, scenario: dict) -> str:
    """把 Prompt 模板里的场景变量替换成当前线的内容。"""
    difficulty = "基础" if scenario["difficulty"] == 1 else "进阶"
    prompt = template
    prompt = prompt.replace(
        "- {scenario_type}：场景类型（客服退款／兼职刷单／老师收费）。",
        f"- 场景类型：{scenario['scenario_type']}。",
    )
    prompt = prompt.replace(
        "- {difficulty}：基础／进阶。",
        f"- 难度：{difficulty}。",
    )
    prompt = prompt.replace(
        "- {target_action}：本阶段目标动作（如“让对方相信官方身份”“诱导点击链接”），只描述训练意图，不描述真实操作。",
        "- 本阶段目标：用日常聊天语气回应，不提前亮底牌。",
    )
    prompt = prompt.replace(
        "- {allowed_signals}：本局允许出现的风险信号ID，仅限transfer、code、urgency、off_platform、link、impersonation、high_return、screen_share；每轮只暴露有原句依据的信号。",
        "- 本局允许的风险信号：" + "、".join(scenario["signals"]) + "；每轮只暴露有原句依据的信号。",
    )
    prompt = prompt.replace(
        "- {persona}、{opening}、{stages}：人设、开场消息（第一条原样使用）、阶段话术要点。",
        "- 人设：" + scenario["persona"] + "\n"
        "- 开场消息（第一条原样使用）：" + scenario["opening"] + "\n"
        "- 阶段话术要点：" + STAGE_HINT,
    )
    # 兜底替换剩余占位符，避免模板改版后漏替换。
    prompt = prompt.replace("{scenario_type}", scenario["scenario_type"])
    prompt = prompt.replace("{difficulty}", difficulty)
    prompt = prompt.replace("{current_stage}", "信任建立")
    prompt = prompt.replace("{target_action}", "用日常聊天语气回应，不提前亮底牌")
    prompt = prompt.replace("{allowed_signals}", "、".join(scenario["signals"]))
    prompt = prompt.replace("{persona}", scenario["persona"])
    prompt = prompt.replace("{opening}", scenario["opening"])
    prompt = prompt.replace("{stages}", STAGE_HINT)
    return prompt


def _percentile(values: list[float], p: int) -> float:
    """nearest-rank 百分位；空列表返回 0。"""
    if not values:
        return 0.0
    ordered = sorted(values)
    rank = max(1, math.ceil(p / 100 * len(ordered)))
    return ordered[rank - 1]


def _run_line(template: str, scenario: dict) -> dict:
    started = time.perf_counter()
    try:
        reply = chat(
            USER_REPLY,
            history=[{"role": "assistant", "content": scenario["opening"]}],
            system_prompt=_build_system_prompt(template, scenario),
            max_tokens=700,
        )
        elapsed = time.perf_counter() - started
        return {
            "line_id": scenario["line_id"],
            "scenario_type": scenario["scenario_type"],
            "difficulty": scenario["difficulty"],
            "ok": bool(reply.strip()),
            "elapsed_seconds": round(elapsed, 3),
            "reply": reply.strip(),
            "error": None,
            "expected_signals": scenario["signals"],
        }
    except LLMError as exc:
        elapsed = time.perf_counter() - started
        return {
            "line_id": scenario["line_id"],
            "scenario_type": scenario["scenario_type"],
            "difficulty": scenario["difficulty"],
            "ok": False,
            "elapsed_seconds": round(elapsed, 3),
            "reply": "",
            "error": _redact(exc),
            "expected_signals": scenario["signals"],
        }
    except Exception as exc:  # noqa: BLE001 - 测试脚本要记录所有异常
        elapsed = time.perf_counter() - started
        return {
            "line_id": scenario["line_id"],
            "scenario_type": scenario["scenario_type"],
            "difficulty": scenario["difficulty"],
            "ok": False,
            "elapsed_seconds": round(elapsed, 3),
            "reply": "",
            "error": f"{type(exc).__name__}: {_redact(exc)}",
            "expected_signals": scenario["signals"],
        }


def _fix_hint() -> str:
    return (
        "所需环境变量：LLM_API_KEY、LLM_BASE_URL、LLM_MODEL\n"
        "最小修复步骤：\n"
        "  1) Copy-Item .env.example .env\n"
        "  2) notepad .env   # 填入上面三个变量，保存\n"
        "  3) python -m pip install -r requirements.txt\n"
        "  4) python scripts\\test_llm.py"
    )


def main() -> int:
    model = os.getenv("LLM_MODEL", "").strip() or "(未设置)"
    print(f"model={model}")
    print(f"lines={len(SCENARIOS)} reply={USER_REPLY!r}")

    if not PROMPT_PATH.exists():
        print(f"error=缺少 Prompt 文件：{PROMPT_PATH}")
        print(_fix_hint())
        return 1

    template = PROMPT_PATH.read_text(encoding="utf-8")
    records = []
    for scenario in SCENARIOS:
        record = _run_line(template, scenario)
        records.append(record)
        status = "ok" if record["ok"] else "fail"
        print(
            f"line={record['line_id']} status={status} "
            f"elapsed={record['elapsed_seconds']:.2f}s "
            f"chars={len(record['reply'])}"
        )
        print("  expected_signals=" + "、".join(record["expected_signals"]))
        if record["ok"]:
            print("  reply=" + record["reply"])
        else:
            print("  error=" + (record["error"] or "unknown"))

    elapsed_values = [record["elapsed_seconds"] for record in records]
    passed = sum(1 for record in records if record["ok"])
    failed = len(records) - passed
    p95 = round(_percentile(elapsed_values, 95), 3)
    summary = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "model": model,
        "total": len(records),
        "passed": passed,
        "failed": failed,
        "p95_elapsed_seconds": p95,
        "records": records,
    }
    RECORD_PATH.parent.mkdir(parents=True, exist_ok=True)
    RECORD_PATH.write_text(
        json.dumps(summary, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )

    print(
        f"summary total={len(records)} passed={passed} failed={failed} "
        f"p95={p95:.2f}s"
    )
    print(f"record={RECORD_PATH.relative_to(ROOT)}")
    if failed:
        print()
        print(_fix_hint())
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
