"""场景数据加载、难度分组与角色 Prompt 组装。

与 Streamlit 无关，命令行脚本和单元测试可以直接复用。
场景文件是 v2 格式（见 data/scenarios.schema.json），同时兼容旧版纯列表。
"""

import json
import re
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
SCENARIOS_PATH = PROJECT_ROOT / "data" / "scenarios.json"
PROMPTS_DIR = PROJECT_ROOT / "prompts"

DIFFICULTY_LABELS = {"basic": "基础", "advanced": "进阶"}
SUPPORTED_PROMPTS = ("scammer_v1.md", "scammer_v0.1.md")

PLACEHOLDER_PATTERN = re.compile(r"\{[a-z_]+\}")


def difficulty_label(value):
    """把 basic/advanced 转成中文标签，未知值原样返回。"""
    return DIFFICULTY_LABELS.get(str(value), str(value))


def load_scenarios(path=None):
    """读取场景文件，兼容 {"scenarios": [...]} 与 [...] 两种写法。"""
    data_path = Path(path or SCENARIOS_PATH)
    raw = json.loads(data_path.read_text(encoding="utf-8"))
    if isinstance(raw, dict):
        return list(raw.get("scenarios") or [])
    return list(raw)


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
    return prompt


def unfilled_placeholders(prompt):
    """列出没被替换掉的 {变量}，方便测试和排查。"""
    return PLACEHOLDER_PATTERN.findall(prompt)
