
import json
from pathlib import Path

import streamlit as st
from dotenv import load_dotenv

from core.llm import chat
from core.analysis import analyze_conversation
from core.db import (
    init_db,
    get_or_create_user,
    create_session,
    add_message,
    get_session,
    list_sessions,
    end_session,
    ensure_analysis_table,
    save_analysis_pending,
    save_analysis_result,
    save_analysis_failed,
    get_analysis,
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
def run_session_analysis(session_id):
    """??????????????????"""
    try:
        save_analysis_pending(session_id)

        session_data = get_session(session_id)
        if session_data is None:
            save_analysis_failed(session_id, "???????????")
            return False

        result = analyze_conversation(session_data["messages"])
        save_analysis_result(session_id, result)
        return True

    except Exception:
        # ?????????????? API Key ??????
        try:
            save_analysis_failed(
                session_id,
                "???????????????",
            )
        except Exception:
            pass

        return False


load_dotenv()

# 初始化数据库，不删除已有数据
init_db(rebuild=False)
ensure_analysis_table()

st.set_page_config(
    page_title="验诈局",
    layout="wide"
)

# 读取诈骗场景数据
SCENARIOS_PATH = Path(__file__).parent / "data" / "scenarios.json"

with SCENARIOS_PATH.open("r", encoding="utf-8") as f:
    scenarios = json.load(f)

if "user_id" not in st.session_state:
    st.session_state.user_id = get_or_create_user("\u8bad\u7ec3\u7528\u6237")



def replay_session(scenario_id, difficulty):
    st.session_state.selected_scenario_id = scenario_id
    st.session_state.replay_difficulty = difficulty
    st.session_state.force_new_session = True
    st.session_state.page_navigation = "\u60c5\u666f\u5bf9\u8bdd"


st.sidebar.title("验诈局")

pages = [
    "训练大厅",
    "情景对话",
    "复盘报告",
    "知识库",
    "排行榜"
]

page = st.sidebar.radio("功能导航", pages, key="page_navigation")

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
                st.session_state.get("force_new_session", False)
                or st.session_state.get("active_scenario_id") != selected_id
                or "session_id" not in st.session_state
            ):
                # 查找当前用户之前的会话
                sessions = list_sessions(st.session_state.user_id)

                # 找到当前场景最近的一次会话
                old_session = None if st.session_state.get(
                    "force_new_session", False
                ) else next(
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
                    replay_difficulty = st.session_state.pop(
                        "replay_difficulty",
                        selected_scenario["difficulty"]
                    )

                    session_id = create_session(
                        st.session_state.user_id,
                        selected_id,
                        replay_difficulty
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
                st.session_state.force_new_session = False
                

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

                    analysis_ok = run_session_analysis(
                        st.session_state.session_id
                    )
                    if not analysis_ok:
                        st.warning("Session ended, but analysis failed. Please retry later.")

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

                    analysis_ok = run_session_analysis(
                        st.session_state.session_id
                    )
                    if not analysis_ok:
                        st.warning("Session ended, but analysis failed. Please retry later.")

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




elif page == "\u590d\u76d8\u62a5\u544a":
    st.title("\u590d\u76d8\u62a5\u544a")

    # Only show completed sessions belonging to the current user.
    report_sessions = [
        item
        for item in list_sessions(st.session_state.user_id)
        if item.get("ended_at")
    ]

    if not report_sessions:
        st.info("\u5b8c\u6210\u4e00\u5c40\u8bad\u7ec3\u540e\uff0c\u8fd9\u91cc\u5c31\u4f1a\u663e\u793a\u4f60\u7684\u590d\u76d8\u62a5\u544a\u3002")
    else:
        scenario_titles = {
            item["id"]: item["title"]
            for item in scenarios
        }

        selected_report_session = st.selectbox(
            "\u9009\u62e9\u8bad\u7ec3\u8bb0\u5f55",
            report_sessions,
            format_func=lambda item: (
                f"{scenario_titles.get(item.get('scenario_id'), '\u672a\u77e5\u573a\u666f')} "
                f"\u00b7 {item.get('started_at', '')} "
                f"\u00b7 #{item['id']}"
            ),
            key="report_session_selector"
        )

        analysis_data = get_analysis(selected_report_session["id"])

        if analysis_data is None:
            st.info("\u672c\u5c40\u5c1a\u672a\u5f00\u59cb\u590d\u76d8\u3002")
            st.button(
                "\u5f00\u59cb\u590d\u76d8",
                key=f"start_analysis_{selected_report_session['id']}",
                on_click=run_session_analysis,
                args=(selected_report_session["id"],)
            )
        elif analysis_data["status"] == "pending":
            st.info("\u590d\u76d8\u4efb\u52a1\u5c1a\u672a\u5b8c\u6210\uff0c\u53ef\u4ee5\u91cd\u65b0\u89e6\u53d1\u3002")
            st.button(
                "\u91cd\u65b0\u590d\u76d8",
                key=f"retry_pending_analysis_{selected_report_session['id']}",
                on_click=run_session_analysis,
                args=(selected_report_session["id"],)
            )
        elif analysis_data["status"] == "failed":
            st.warning("\u672c\u5c40\u590d\u76d8\u5206\u6790\u5931\u8d25\uff0c\u53ef\u4ee5\u91cd\u8bd5\u3002")
            st.button(
                "\u91cd\u8bd5\u590d\u76d8",
                key=f"retry_failed_analysis_{selected_report_session['id']}",
                on_click=run_session_analysis,
                args=(selected_report_session["id"],)
            )
        elif analysis_data["status"] == "completed":
            result = analysis_data.get("result") or {}

            total = int(result.get("total", 0))
            dangerous_action = bool(result.get("dangerous_action", False))

            if dangerous_action or total < 60:
                risk_level = "\u9ad8\u98ce\u9669"
                st.error(f"\u98ce\u9669\u7b49\u7ea7\uff1a{risk_level}")
            elif total < 80:
                risk_level = "\u4e2d\u98ce\u9669"
                st.warning(f"\u98ce\u9669\u7b49\u7ea7\uff1a{risk_level}")
            else:
                risk_level = "\u4f4e\u98ce\u9669"
                st.success(f"\u98ce\u9669\u7b49\u7ea7\uff1a{risk_level}")

            st.metric("\u8bad\u7ec3\u603b\u5206", f"{total} / 100")

            st.subheader("\u56db\u9879\u80fd\u529b\u8bc4\u5206")
            col1, col2, col3, col4 = st.columns(4)

            col1.metric(
                "\u98ce\u9669\u8bc6\u522b",
                f"{result.get('risk_recognition', 0)} / 30"
            )
            col2.metric(
                "\u5b89\u5168\u51b3\u7b56",
                f"{result.get('safety_decision', 0)} / 30"
            )
            col3.metric(
                "\u6838\u5b9e\u610f\u8bc6",
                f"{result.get('verification', 0)} / 25"
            )
            col4.metric(
                "\u6c9f\u901a\u6548\u7387",
                f"{result.get('communication', 0)} / 15"
            )

            if dangerous_action:
                st.error(
                    "\u5371\u9669\u64cd\u4f5c\u8b66\u793a\uff1a"
                    "\u68c0\u6d4b\u5230\u4f60\u660e\u786e\u63a5\u53d7\u4e86\u5371\u9669\u64cd\u4f5c\uff0c"
                    "\u5b89\u5168\u51b3\u7b56\u5206\u5df2\u53d7\u5230\u6263\u51cf\u3002"
                )

            # Match each Judge result to its original message by message ID.
            st.subheader("\u8bad\u7ec3\u5bf9\u8bdd\u4e0e\u98ce\u9669\u8bc1\u636e")

            session_data = get_session(selected_report_session["id"])
            messages = session_data.get("messages", []) if session_data else []

            judge_results = result.get("judge_results") or []
            judge_by_message_id = {
                str(item.get("message_id")): item
                for item in judge_results
                if isinstance(item, dict) and item.get("message_id") is not None
            }

            for message in messages:
                role = message.get("role")
                if role not in ("user", "assistant"):
                    continue

                content = message.get("content", message.get("text", ""))
                message_id = message.get("id", message.get("message_id"))

                with st.chat_message(role):
                    # st.write displays user content as text, not executable HTML.
                    st.write(content)

                    judge_item = judge_by_message_id.get(str(message_id))

                    if judge_item:
                        labels = judge_item.get("label") or []
                        if isinstance(labels, list):
                            label_text = ", ".join(str(item) for item in labels)
                        else:
                            label_text = str(labels)

                        evidence = str(judge_item.get("evidence") or "").strip()
                        severity = str(judge_item.get("severity") or "low").lower()

                        if evidence or label_text:
                            evidence_text = (
                                f"\u98ce\u9669\u6807\u7b7e\uff1a{label_text}\n"
                                f"\u98ce\u9669\u8bc1\u636e\uff1a{evidence}"
                            )

                            if severity == "high":
                                st.error(evidence_text)
                            elif severity == "medium":
                                st.warning(evidence_text)
                            else:
                                st.caption(evidence_text)

            st.subheader("\u4e0b\u4e00\u6b21\u6539\u8fdb\u5efa\u8bae")

            suggestions = []
            for item in judge_results:
                if not isinstance(item, dict):
                    continue

                labels = item.get("label") or []
                suggestion = str(item.get("suggestion") or "").strip()

                if labels and suggestion and suggestion not in suggestions:
                    suggestions.append(suggestion)

                if len(suggestions) == 3:
                    break

            fallback_suggestions = [
                "\u9047\u5230\u8f6c\u8d26\u3001\u4ed8\u6b3e\u8981\u6c42\uff0c\u5148\u505c\u4e0b\u64cd\u4f5c\uff0c\u4e0d\u8981\u6025\u4e8e\u8f6c\u8d26\u3002",
                "\u6d89\u53ca\u9a8c\u8bc1\u7801\u3001\u5c4f\u5e55\u5171\u4eab\u65f6\uff0c\u4e0d\u8981\u968f\u610f\u63d0\u4f9b\u6216\u5f00\u542f\u3002",
                "\u9047\u5230\u53ef\u7591\u8981\u6c42\uff0c\u901a\u8fc7\u5b98\u65b9\u6e20\u9053\u72ec\u7acb\u6838\u5b9e\u5bf9\u65b9\u8eab\u4efd\u3002"
            ]

            for suggestion in fallback_suggestions:
                if len(suggestions) >= 3:
                    break
                if suggestion not in suggestions:
                    suggestions.append(suggestion)

            for index, suggestion in enumerate(suggestions[:3], start=1):
                st.write(f"{index}. {suggestion}")

            st.button(
                "\u518d\u7ec3\u4e00\u6b21",
                key=f"replay_session_{selected_report_session['id']}",
                on_click=replay_session,
                args=(
                    selected_report_session["scenario_id"],
                    selected_report_session["difficulty"]
                )
            )

        else:
            st.warning("\u590d\u76d8\u72b6\u6001\u6682\u65f6\u65e0\u6cd5\u8bc6\u522b\u3002")

elif page == "知识库":
    st.title("反诈知识库")

elif page == "排行榜":
    st.title("训练排行榜")