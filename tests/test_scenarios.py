"""场景数据与 Prompt 组装的单元测试（不依赖 Streamlit）。"""

import json
from pathlib import Path

import pytest

from core.scenarios import (
    END_SIGNAL,
    available_difficulties,
    build_system_prompt,
    difficulty_label,
    find_variant,
    group_by_type,
    index_by_id,
    load_scammer_prompt,
    load_scenarios,
    load_supplement,
    split_end_signal,
    structured_flags,
    stage_for_round,
    unfilled_placeholders,
)

DATA_PATH = Path(__file__).resolve().parent.parent / "data" / "scenarios.json"


@pytest.fixture(scope="module")
def scenarios():
    return load_scenarios(DATA_PATH)


def test_loads_v2_container(scenarios):
    raw = json.loads(DATA_PATH.read_text(encoding="utf-8"))
    assert raw["schema_version"] == 2
    assert len(scenarios) == 6
    assert {item["scam_type"] for item in scenarios} == {"冒充客服退款", "兼职刷单", "冒充老师收费"}


def test_every_scenario_has_required_fields(scenarios):
    required = {
        "id", "title", "scam_type", "difficulty", "persona", "opening",
        "stages", "max_turns", "red_flags", "safe_actions", "debrief", "expected_signals",
    }
    for item in scenarios:
        assert required <= set(item), f"{item['id']} 缺少字段：{required - set(item)}"
        assert item["difficulty"] in ("basic", "advanced")
        assert item["max_turns"] == (10 if item["difficulty"] == "basic" else 12)
        assert len(item["stages"]) == 4
        assert item["persona"]["name"] and item["persona"]["role"]


def test_groups_and_variants(scenarios):
    grouped = group_by_type(scenarios)
    assert len(grouped) == 3
    assert available_difficulties(scenarios, "冒充客服退款") == ["basic", "advanced"]
    assert find_variant(scenarios, "冒充客服退款", "advanced")["difficulty"] == "advanced"
    assert find_variant(scenarios, "冒充客服退款", "unknown") is None
    assert index_by_id(scenarios)["refund_basic_01"]["scam_type"] == "冒充客服退款"


def test_stage_moves_forward_with_rounds(scenarios):
    scenario = find_variant(scenarios, "冒充客服退款", "basic")
    assert stage_for_round(scenario, 0)["current_stage"] == 1
    assert stage_for_round(scenario, 2)["current_stage"] == 2
    assert stage_for_round(scenario, 9)["current_stage"] == 4
    assert stage_for_round({"stages": []}, 3)["current_stage"] == 1


def test_prompt_is_fully_filled(scenarios):
    scenario = find_variant(scenarios, "兼职刷单", "advanced")
    prompt = build_system_prompt(scenario, 3)
    assert unfilled_placeholders(prompt) == []
    assert scenario["scam_type"] in prompt
    assert "advanced" in prompt
    assert scenario["persona"]["name"] in prompt
    assert "2·" in prompt or "3·" in prompt


def test_v01_template_still_works(scenarios):
    scenario = find_variant(scenarios, "冒充老师收费", "basic")
    template = "{persona}\n{opening}\n{stages}\n{red_flags}\n难度：{difficulty}"
    prompt = build_system_prompt(scenario, 0, template=template)
    assert unfilled_placeholders(prompt) == []
    assert "基础" in prompt


def test_difficulty_labels():
    assert difficulty_label("basic") == "基础"
    assert difficulty_label("advanced") == "进阶"
    assert difficulty_label("unknown") == "unknown"


def test_real_prompt_file_is_used():
    prompt = load_scammer_prompt()
    assert "情景" in prompt or "诈骗" in prompt


def test_prompt_carries_end_signal_protocol(scenarios):
    prompt = build_system_prompt(find_variant(scenarios, "兼职刷单", "basic"), 2)
    assert END_SIGNAL in prompt
    assert "系统协议" in prompt


def test_split_end_signal_strips_marker():
    text, ended = split_end_signal("这单就先到这儿，你考虑好了再说。\n<END>\n")
    assert ended is True
    assert text == "这单就先到这儿，你考虑好了再说。"
    assert END_SIGNAL not in text


def test_split_end_signal_keeps_normal_reply():
    text, ended = split_end_signal("你把保证金转到这个账户就行。")
    assert ended is False
    assert text == "你把保证金转到这个账户就行。"


def test_split_end_signal_handles_empty_and_inline_marker():
    assert split_end_signal("") == ("", False)
    text, ended = split_end_signal("好的<END>")
    assert ended is True
    assert text == "好的"


def test_supplement_is_merged_into_scenarios(scenarios):
    supplement = load_supplement()
    assert len(supplement) == 6
    enriched = [item for item in scenarios if item["id"] in supplement]
    assert len(enriched) == 6
    for item in enriched:
        flags = structured_flags(item)
        assert flags, item["id"]
        for flag in flags:
            assert flag["label"] in {
                "transfer",
                "code",
                "urgency",
                "off_platform",
                "link",
                "impersonation",
                "high_return",
                "screen_share",
            }
            assert flag["severity"] in {"high", "medium", "low"}
            assert flag["evidence"].strip()


def test_supplement_missing_file_keeps_scenarios_as_is(tmp_path):
    plain = load_scenarios(DATA_PATH, supplement_path=tmp_path / "nope.json")
    assert len(plain) == 6
    assert all("red_flags_structured" not in item for item in plain)


def test_supplement_bad_json_is_ignored(tmp_path):
    broken = tmp_path / "broken.json"
    broken.write_text("{not json", encoding="utf-8")
    assert load_supplement(broken) == {}
    plain = load_scenarios(DATA_PATH, supplement_path=broken)
    assert all("red_flags_structured" not in item for item in plain)
