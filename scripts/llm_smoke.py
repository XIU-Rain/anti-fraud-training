"""角色 Prompt 三联冒烟测试：确认当前场景 + Prompt 能正常对话。

用法：
    python -m scripts.llm_smoke                       # 默认冒充客服·基础
    python -m scripts.llm_smoke --scenario brush_advanced_01

注意：会真实调用 LLM，消耗少量 token。
"""

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from dotenv import load_dotenv  # noqa: E402

from core.llm import chat  # noqa: E402
from core.scenarios import build_system_prompt, load_scammer_prompt, load_scenarios  # noqa: E402


def main():
    parser = argparse.ArgumentParser(description="角色 Prompt 冒烟测试")
    parser.add_argument("--scenario", default="refund_basic_01", help="场景 id")
    args = parser.parse_args()

    load_dotenv()
    scenarios = {item["id"]: item for item in load_scenarios()}
    scenario = scenarios.get(args.scenario)
    if scenario is None:
        raise SystemExit(f"未知场景：{args.scenario}；可选：{', '.join(scenarios)}")

    system_prompt = build_system_prompt(scenario, 0, template=load_scammer_prompt())

    print(f"\n场景：{scenario['title']}（{scenario['difficulty']}）")
    print("\n第一轮 AI 回复：")
    reply1 = chat("请按照场景设定开始训练。", system_prompt=system_prompt)
    print(reply1)

    user_message1 = "我不太确定这件事，为什么要先交钱？"
    print("\n第二轮 AI 回复：")
    reply2 = chat(
        user_message1,
        history=[{"role": "assistant", "content": reply1}],
        system_prompt=system_prompt,
    )
    print(reply2)

    user_message2 = "我可以自己去官方平台核实一下吗？"
    print("\n第三轮 AI 回复：")
    reply3 = chat(
        user_message2,
        history=[
            {"role": "assistant", "content": reply1},
            {"role": "user", "content": user_message1},
            {"role": "assistant", "content": reply2},
        ],
        system_prompt=system_prompt,
    )
    print(reply3)


if __name__ == "__main__":
    main()
