
"""场景数据加载、难度分组与角色 Prompt 组装。

与 Streamlit 无关，命令行脚本和单元测试可以直接复用。
场景文件是 v2 格式（见 data/scenarios.schema.json），同时兼容旧版纯列表。
"""

import json
import re
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
SCENARIOS_PATH = PROJECT_ROOT / "data" / "scenarios.json"
SUPPLEMENT_PATH = PROJECT_ROOT / "data" / "scenarios_d4_supplement.json"
PROMPTS_DIR = PROJECT_ROOT / "prompts"

DIFFICULTY_LABELS = {"basic": "基础", "advanced": "进阶"}
SUPPORTED_PROMPTS = ("scammer_v1.md", "scammer_v0.1.md")

# 结构化风险点允许的标签与严重度（与 Judge 的 8 标签、三档 severity 对齐）
RISK_LABELS = (
    "transfer",
    "code",
    "urgency",
    "off_platform",
    "link",
    "impersonation",
    "high_return",
    "screen_share",
)
SEVERITIES = ("high", "medium", "low")

# 模型说「这局该结束了」时用的控制信号，避免它用正文宣称结束而系统还在等输入
END_SIGNAL = "<END>"

END_SIGNAL_PROMPT = (
    "\n\n【系统协议（必须遵守）】\n"
    "- 本局什么时候结束由系统判定，你只负责用一句符合人设的话收尾。\n"
    "- 当你认为这局该结束时（学生识破、拒绝、坚持核实，或已到收尾轮），"
    f"在回复的最后单独一行输出 {END_SIGNAL}。\n"
    "- 其他任何情况都不要输出这个标记。\n"
    "- 不要用文字宣称「本局训练结束」「训练到此结束」，也不要点破这是模拟训练；"
    "这些提示由系统负责给出。\n"
)

PLACEHOLDER_PATTERN = re.compile(r"\{[a-z_]+\}")


def difficulty_label(value):
    """把 basic/advanced 转成中文标签，未知值原样返回。"""
    return DIFFICULTY_LABELS.get(str(value), str(value))


def _read_json(path):
    """读一个 JSON 文件；文件缺失或格式坏了都返回 None，让主流程不崩。"""
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def _normalize_flags(raw_flags):
    """把补充数据里的 red_flags_structured 收成 {label, evidence, severity}。"""
    flags = []
    for item in raw_flags or []:
        if not isinstance(item, dict):
            continue
        label = str(item.get("label") or "").strip()
        evidence = str(item.get("evidence") or "").strip()
        if label not in RISK_LABELS or not evidence:
            continue
        severity = str(item.get("severity") or "").strip().lower()
        flags.append(
            {
                "label": label,
                "evidence": evidence,
                "severity": severity if severity in SEVERITIES else "low",
            }
        )
    return flags


def load_supplement(path=None):
    """读取 B 线的场景补充标注，返回 {scenario_id: {...}}；缺失时返回空字典。"""
    raw = _read_json(path or SUPPLEMENT_PATH)
    if not isinstance(raw, dict):
        return {}
    merged = {}
    for item in raw.get("scenarios") or []:
        if not isinstance(item, dict) or not item.get("id"):
            continue
        flags = _normalize_flags(item.get("red_flags_structured"))
        if not flags:
            continue
        merged[item["id"]] = {
            "red_flags_structured": flags,
            "source_status": item.get("source_status"),
            "supplement_version": raw.get("version"),
        }
    return merged


def load_scenarios(path=None, supplement_path=None):
    """读取场景文件，兼容 {"scenarios": [...]} 与 [...] 两种写法。

    若存在 supplementation 文件，会把 red_flags_structured 合并进对应场景，
    供复盘页展示「结构化风险点」；补充文件缺失或损坏时按原样返回。
    """
    data_path = Path(path or SCENARIOS_PATH)
    raw = json.loads(data_path.read_text(encoding="utf-8"))
    scenarios = list(raw.get("scenarios") or []) if isinstance(raw, dict) else list(raw)

    supplement = load_supplement(supplement_path)
    if not supplement:
        return scenarios

    enriched = []
    for scenario in scenarios:
        extra = supplement.get(scenario.get("id"))
        if not extra:
            enriched.append(scenario)
            continue
        merged = dict(scenario)
        merged.update(extra)
        enriched.append(merged)
    return enriched


def structured_flags(scenario):
    """取场景的结构化风险点，没有时返回空列表。"""
    return list((scenario or {}).get("red_flags_structured") or [])


def index_by_id(scenarios):
    """按场景 id 建索引。"""
    return {item["id"]: item for item in scenarios}


def group_by_type(scenarios):
    """按 scam_type 分组，保持文件里的先后顺序（大厅一列一类）。"""
    grouped = {}
    for item in scenarios:
        grouped.setdefault(item["scam_type"], []).append(item)
    return grouped


def find_variant(scenarios, scam_type, difficulty):
    """找同一诈骗类型下的指定难度版本，找不到返回 None。"""
    for item in scenarios:
        if item["scam_type"] == scam_type and item["difficulty"] == difficulty:
            return item
    return None


def available_difficulties(scenarios, scam_type):
    """列出某类场景实际存在的难度（大厅里只显示这些）。"""
    return [item["difficulty"] for item in scenarios if item["scam_type"] == scam_type]


def load_scammer_prompt(prompt_dir=None):
    """读取角色 Prompt：优先 v1，缺失时回落到 v0.1。"""
    base = Path(prompt_dir or PROMPTS_DIR)
    for name in SUPPORTED_PROMPTS:
        path = base / name
        if path.exists():
            return path.read_text(encoding="utf-8")
    raise FileNotFoundError(f"缺少角色 Prompt：{base} 下没有 {SUPPORTED_PROMPTS}")


def stage_for_round(scenario, round_count):
    """按已进行的轮数把对话均分到各阶段（B 未给推进规则，先均分）。"""
    stages = scenario.get("stages") or []
    if not stages:
        return {"current_stage": 1, "stage_name": "训练", "target_action": "保持人设", "allowed_signals": []}

    max_turns = max(1, int(scenario.get("max_turns") or 10))
    rounds_per_stage = max(1, max_turns // len(stages))
    index = min(max(0, int(round_count)) // rounds_per_stage, len(stages) - 1)
    return stages[index]


def format_persona(persona, structured):
    """v1 需要结构化人设（JSON），v0.1 只接受一句文字描述。"""
    if isinstance(persona, str):
        return persona
    if structured:
        return json.dumps(persona, ensure_ascii=False)
    return "，".join(str(persona.get(key, "")) for key in ("name", "role", "tone", "background") if persona.get(key))


def build_system_prompt(scenario, round_count, template=None):
    """把场景变量填进角色 Prompt，返回可直接交给 LLM 的 system prompt。"""
    template = load_scammer_prompt() if template is None else template
    stage = stage_for_round(scenario, round_count)
    is_v01 = "{red_flags}" in template
    max_turns = str(scenario.get("max_turns", 10))

    prompt = template
    prompt = prompt.replace("{scam_type}", str(scenario.get("scam_type", "")))
    prompt = prompt.replace("{difficulty}", difficulty_label(scenario.get("difficulty")) if is_v01 else str(scenario.get("difficulty", "")))
    prompt = prompt.replace("{max_turns}", max_turns)
    prompt = prompt.replace("{max_rounds}", max_turns)
    prompt = prompt.replace("{current_stage}", f'{stage.get("current_stage", 1)}·{stage.get("stage_name", "训练")}')
    prompt = prompt.replace("{target_action}", str(stage.get("target_action", "")))
    prompt = prompt.replace("{allowed_signals}", "、".join(stage.get("allowed_signals") or []) or "无")
    prompt = prompt.replace("{persona}", format_persona(scenario.get("persona", ""), structured=not is_v01))
    prompt = prompt.replace("{opening}", str(scenario.get("opening", "")))
    prompt = prompt.replace("{stages}", json.dumps(scenario.get("stages") or [], ensure_ascii=False))
    prompt = prompt.replace("{red_flags}", json.dumps(scenario.get("red_flags") or [], ensure_ascii=False))
    return prompt + END_SIGNAL_PROMPT


def split_end_signal(reply):
    """把模型回复里的结束标记拆出来，返回 (干净正文, 是否结束)。

    约定：模型认为本局结束时，会在最后单独输出 END_SIGNAL；
    这里去掉标记，正文照常展示，由页面负责真正收尾。
    """
    text = reply or ""
    ended = END_SIGNAL in text
    if ended:
        text = text.replace(END_SIGNAL, "")
    lines = [line.rstrip() for line in text.splitlines()]
    while lines and not lines[-1].strip():
        lines.pop()
    return "\n".join(lines).strip(), ended


def unfilled_placeholders(prompt):
    """列出没被替换掉的 {变量}，方便测试和排查。"""
    return PLACEHOLDER_PATTERN.findall(prompt)
