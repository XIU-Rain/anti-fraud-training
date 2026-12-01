# -*- coding: utf-8 -*-
"""场景配置加载、校验与查询。

对应 D2-C：
- load_scenarios()
- get_scenario(id, difficulty)
- validate_scenario()
- 启动时校验必填字段；JSON / 字段错误直接抛出，不静默跳过
"""

import json
import os
from typing import List, Dict, Optional

# 项目根目录（core/ 的上一级）
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCENARIOS_PATH = os.path.join(BASE_DIR, "data", "scenarios.json")

# 必填字段 + 允许的难度
REQUIRED_FIELDS = ("id", "name", "difficulty", "description")
ALLOWED_DIFFICULTIES = ("easy", "medium", "hard")

# 简单缓存
_scenarios_cache: Optional[List[Dict]] = None


class ScenarioValidationError(Exception):
    """场景配置校验失败。"""


def validate_scenario(scenario: Dict) -> None:
    """校验单个场景配置。

    - 必填字段
    - 类型
    - difficulty 是否在允许范围
    - id 不能为空
    """
    if not isinstance(scenario, dict):
        raise ScenarioValidationError(f"场景必须是字典，当前类型：{type(scenario).__name__}")

    # 必填字段检查
    missing = [field for field in REQUIRED_FIELDS if field not in scenario]
    if missing:
        raise ScenarioValidationError(
            f"场景缺少必填字段：{', '.join(missing)} | 内容：{scenario}"
        )

    # 简单类型 / 非空检查
    if not str(scenario["id"]).strip():
        raise ScenarioValidationError("场景 id 不能为空")

    if not str(scenario["name"]).strip():
        raise ScenarioValidationError(f"场景 {scenario.get('id')} 的 name 不能为空")

    difficulty = scenario["difficulty"]
    if difficulty not in ALLOWED_DIFFICULTIES:
        raise ScenarioValidationError(
            f"场景 {scenario['id']} 的 difficulty='{difficulty}'，"
            f"只允许：{ALLOWED_DIFFICULTIES}"
        )

    if not isinstance(scenario["description"], str) or not scenario["description"].strip():
        raise ScenarioValidationError(
            f"场景 {scenario['id']} 的 description 必须是非空字符串"
        )


def load_scenarios(path: str = SCENARIOS_PATH, use_cache: bool = True) -> List[Dict]:
    """加载并校验全部场景。

    :param path: JSON 文件路径
    :param use_cache: 是否使用缓存
    :return: 校验通过后的场景列表
    """
    global _scenarios_cache

    if use_cache and _scenarios_cache is not None:
        return _scenarios_cache

    if not os.path.exists(path):
        raise FileNotFoundError(f"场景配置文件不存在：{path}")

    try:
        with open(path, "r", encoding="utf-8") as f:
            scenarios = json.load(f)
    except json.JSONDecodeError as e:
        raise ScenarioValidationError(f"JSON 格式错误：{e}") from e

    if not isinstance(scenarios, list):
        raise ScenarioValidationError("scenarios.json 顶层必须是列表")

    # 逐条校验；重复 id 也检查
    seen_ids = set()
    validated: List[Dict] = []

    for index, scenario in enumerate(scenarios, start=1):
        validate_scenario(scenario)
        scenario_id = scenario["id"]

        if scenario_id in seen_ids:
            raise ScenarioValidationError(f"场景 id 重复：{scenario_id}")
        seen_ids.add(scenario_id)

        validated.append(scenario)

    if use_cache:
        _scenarios_cache = validated

    return validated


def get_scenario(
    scenario_id: str,
    difficulty: Optional[str] = None,
) -> Dict:
    """根据 id（可选 difficulty）获取场景。

    :param scenario_id: 场景 id
    :param difficulty: 可选，指定难度
    :return: 匹配到的场景
    :raises ScenarioValidationError: 找不到匹配场景
    """
    scenarios = load_scenarios()

    for scenario in scenarios:
        if scenario["id"] != scenario_id:
            continue

        if difficulty is None or scenario["difficulty"] == difficulty:
            return scenario

    raise ScenarioValidationError(
        f"未找到场景：id='{scenario_id}', difficulty='{difficulty}'"
    )


def reload_scenarios() -> List[Dict]:
    """清除缓存并重新加载，用于配置更新。"""
    global _scenarios_cache
    _scenarios_cache = None
    return load_scenarios()
