
import json
from pathlib import Path

import streamlit as st
from dotenv import load_dotenv

from core.llm import chat
from core.db import (
    init_db,
    get_or_create_user,
    create_session,
    add_message,
    get_session,
    list_sessions,
    end_session
)

# 加载 .env 中的 AI 配置
def wants_official_verification(text):
    """判断用户是否主动选择通过官方渠道核实。"""

    verification_targets = (
        "官方客服",
        "官方app",
        "官方 App",
        "官方渠道",
        "官网",
        "平台客服",
        "平台官方"
    )

    verification_actions = (
        "核实",
        "确认",
        "查证",
        "联系",
        "咨询",
        "打电话",
        "拨打",
        "通过",
        "自己去"
    )

    text_lower = text.lower()

    return (
        any(target.lower() in text_lower for target in verification_targets)
        and any(action in text_lower for action in verification_actions)
    )
load_dotenv()

# 初始化数据库，不删除已有数据
init_db(rebuild=False)

st.set_page_config(
    page_title="验诈局",
    layout="wide"
)

# 读取诈骗场景数据
SCENARIOS_PATH = Path(__file__).parent / "data" / "scenarios.json"

with SCENARIOS_PATH.open("r", encoding="utf-8") as f:
    scenarios = json.load(f)

st.sidebar.title("验诈局")

pages = [
    "训练大厅",
    "情景对话",
    "复盘报告",
    "知识库",
    "排行榜"
]

page = st.sidebar.radio("功能导航", pages)

if page == "训练大厅":
    st.title("训练大厅")
    st.write("选择一个诈骗场景，开始训练。")

    st.subheader("可选训练场景")

    for scenario in scenarios:
        with st.container(border=True):
            st.subheader(scenario["title"])
            st.write("场景类别：", scenario["category"])
            st.write("难度：", scenario["difficulty"])
            st.write("角色设定：", scenario["persona"])

            if st.button(
                "选择这个场景",
                key=f"select_{scenario['id']}"
            ):
                st.session_state.selected_scenario_id = scenario["id"]
                st.success(f"已选择：{scenario['title']}")

elif page == "情景对话":
    st.title("情景对话")

    # 获取之前选择的场景 ID
    selected_id = st.session_state.get("selected_scenario_id")

    if selected_id is None:
        st.warning("请先到训练大厅选择一个诈骗场景。")
    else:
        # 根据 ID 找到对应场景
        selected_scenario = next(
            (item for item in scenarios if item["id"] == selected_id),
            None
        )

        if selected_scenario is None:
            st.error("没有找到对应的训练场景。")
        else:

            # 初始化用户，只创建一次
            if "user_id" not in st.session_state:
                st.session_state.user_id = get_or_create_user("训练用户")

            
            # 如果切换了场景，或者当前没有会话，就尝试恢复旧会话
            if (
                st.session_state.get("active_scenario_id") != selected_id
                or "session_id" not in st.session_state
            ):
                # 查找当前用户之前的会话
                sessions = list_sessions(st.session_state.user_id)

                # 找到当前场景最近的一次会话
                old_session = next(
                    (
                        item for item in sessions
                        if item["scenario_id"] == selected_id
                    ),
                    None
                )

                if old_session is not None:
                    # 恢复已有会话
                    session_id = old_session["id"]
                    session_data = get_session(session_id)

                    st.session_state.chat_messages = [
                        {
                            "role": message["role"],
                            "content": message["content"]
                        }
                        for message in session_data["messages"]
                        if message["role"] in ("user", "assistant")
                    ]

                    st.session_state.session_id = session_id
                    st.session_state.finished = bool(old_session.get("ended_at"))

                    # 根据已有消息恢复轮数
                    st.session_state.round_count = sum(
                        1 for message in st.session_state.chat_messages
                        if message["role"] == "user"
                    )

                else:
                    # 没有旧会话，创建新会话
                    session_id = create_session(
                        st.session_state.user_id,
                        selected_id,
                        selected_scenario["difficulty"]
                    )

                    st.session_state.session_id = session_id
                    st.session_state.finished = False    

                    # 初始化开场白
                    st.session_state.chat_messages = [
                        {
                            "role": "assistant",
                            "content": selected_scenario["opening"]
                        }
                    ]

                    # 将开场白保存到数据库
                    add_message(
                        session_id,
                        "assistant",
                        selected_scenario["opening"]
                    )

                    st.session_state.round_count = 0

                st.session_state.active_scenario_id = selected_id
                

                # 读取 AI 角色提示词
                prompt_path = (
                    Path(__file__).parent
                    / "prompts"
                    / "scammer_v0.1.md"
                )

                with prompt_path.open("r", encoding="utf-8") as f:
                    prompt = f.read()

                # 将场景信息填入提示词
                system_prompt = (
                    prompt
                    .replace("{persona}", selected_scenario["persona"])
                    .replace("{opening}", selected_scenario["opening"])
                    .replace(
                        "{stages}",
                        json.dumps(
                            selected_scenario["stages"],
                            ensure_ascii=False
                        )
                    )
                    .replace(
                        "{red_flags}",
                        json.dumps(
                            selected_scenario["red_flags"],
                            ensure_ascii=False
                        )
                    )
                    .replace(
                        "{difficulty}",
                        selected_scenario["difficulty"]
                    )
                )

                st.session_state.system_prompt = system_prompt


            st.subheader(selected_scenario["title"])

            st.write("**训练角色：**")
            st.write(selected_scenario["persona"])

            st.divider()

            st.subheader("训练对话")

            # 展示历史聊天记录
            for message in st.session_state.chat_messages:
                with st.chat_message(message["role"]):
                    st.write(message["content"])

                        # 用户输入消息
            if st.session_state.finished:
                st.info("本局训练已结束，无法继续发送消息。")
                user_input = None
            else:
                user_input = st.chat_input("请输入你的回复……")

            if user_input and not st.session_state.finished:
                # 保存用户消息
                st.session_state.chat_messages.append({
                    "role": "user",
                    "content": user_input
                })

                add_message(
                    st.session_state.session_id,
                    "user",
                    user_input
                )
                # 训练轮数加一
                st.session_state.round_count += 1
                # 获取当前场景允许的最大训练轮数
                max_rounds = selected_scenario.get("max_rounds", 10)

                
                # 判断是否达到最大训练轮数
                if st.session_state.round_count >= max_rounds:
                    st.session_state.finished = True

                    end_session(st.session_state.session_id)

                    safe_reply = (
                        f"本局训练已达到最大轮数 {max_rounds} 轮，训练自动结束。"
                        "请回顾本次对话中的风险信号，"
                        "不要点击陌生链接，不要提供验证码或银行卡信息。"
                        "如有疑问，请通过官方渠道核实。"
                    )

                    st.session_state.chat_messages.append({
                        "role": "assistant",
                        "content": safe_reply
                    })

                    add_message(
                        st.session_state.session_id,
                        "assistant",
                        safe_reply
                    )

                    st.success("已达到最大训练轮数，本局训练自动结束！")

                # 如果没有达到最大轮数，再判断官方核实意图
                elif wants_official_verification(user_input):
                    st.session_state.finished = True

                    end_session(st.session_state.session_id)

                    safe_reply = (
                        "你选择先通过官方渠道核实，这是正确的做法。"
                        "本轮训练已安全结束。"
                        "请退出对方提供的链接或联系方式，"
                        "自行打开官方App或拨打官方客服电话核实。"
                        "不要提供短信验证码、银行卡信息，也不要开启屏幕共享。"
                    )

                    st.session_state.chat_messages.append({
                        "role": "assistant",
                        "content": safe_reply
                    })

                    add_message(
                        st.session_state.session_id,
                        "assistant",
                        safe_reply
                    )

                    st.success("训练已安全结束！")

                else:
                    # 获取之前的对话历史
                    history = [
                        message
                        for message in st.session_state.chat_messages[:-1]
                        if message["role"] in ("user", "assistant")
                    ]

                    try:
                        with st.spinner("AI 正在回复……"):
                            reply = chat(
                                user_input,
                                history=history,
                                system_prompt=st.session_state.system_prompt
                            )

                        # 保存 AI 回复
                        st.session_state.chat_messages.append({
                            "role": "assistant",
                            "content": reply
                        })

                        add_message(
                            st.session_state.session_id,
                            "assistant",
                            reply
                        )

                    except Exception as e:
                        st.error(
                            f"AI 回复失败，请稍后重试。错误信息：{e}"
                        )

                st.rerun()




elif page == "复盘报告":
    st.title("复盘报告")

elif page == "知识库":
    st.title("反诈知识库")

elif page == "排行榜":
    st.title("训练排行榜")