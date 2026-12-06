"""验诈局 · 反诈情景模拟训练（Streamlit 单文件入口）。

只负责界面与页面状态：场景数据、Prompt 组装、评分、存储、LLM 调用
分别在 core/ 下，方便命令行脚本与单元测试复用。
"""

import json
import logging
import os
import re
from uuid import uuid4

import streamlit as st
from dotenv import load_dotenv

from core.analysis import analyze_conversation
from core.analytics import (
    DIMENSIONS,
    build_compare_chart,
    build_radar_chart,
    build_scenario_bar,
    build_trend_chart,
    export_sessions_csv,
    get_first_vs_latest,
    get_latest_dims,
    get_leaderboard,
    get_progress,
    get_scenario_breakdown,
    get_user_summary,
    get_weakest_scenario,
)
from core.db import (
    add_message,
    create_session,
    end_session,
    ensure_analysis_table,
    get_analysis,
    get_or_create_user,
    get_session,
    init_db,
    list_sessions,
    list_unscored_analyses,
    save_analysis_failed,
    save_analysis_pending,
    save_analysis_result,
    save_session_result,
)
from core.formatting import escape_html, highlight_evidence
from core.knowledge import filter_cards, group_by_category, load_knowledge
from core.llm import chat
from core.report import (
    LABEL_NAMES,
    build_judge_index,
    classify_risk_level,
    collect_suggestions,
    label_names,
)
from core.privacy import scrub
from core.scenarios import (
    build_system_prompt,
    difficulty_label,
    find_variant,
    group_by_type,
    index_by_id,
    load_scammer_prompt,
    load_scenarios,
    split_end_signal,
    structured_flags,
)

logger = logging.getLogger(__name__)

PAGES = ("训练大厅", "情景对话", "复盘报告", "成长报告", "历史记录", "知识库", "排行榜")
SEVERITY_LABELS = {"high": "高", "medium": "中", "low": "低"}
RISK_CLASSES = {"高风险": "chip-high", "中风险": "chip-medium", "低风险": "chip-low"}

MAX_TURNS_REPLY = (
    "本局训练已达到最大轮数 {max_turns} 轮，训练自动结束。"
    "请回顾本次对话中的风险信号，不要点击陌生链接，不要提供验证码或银行卡信息。"
    "如有疑问，请通过官方渠道核实。"
)
SAFE_EXIT_REPLY = "本局训练已结束。你可以查看逐句复盘，看看哪些话术其实都是危险信号。"
RETRY_HINT = "对方暂时没有回应，你的消息已经保存，可以直接重试。"
# 单条消息上限：超过就截断（接口对超长输入会慢到超时，也浪费 token）
MAX_INPUT_CHARS = 5000
EMPTY_INPUT_HINT = "请输入内容后再发送。"
TOO_LONG_HINT = f"单条消息最多 {MAX_INPUT_CHARS} 字，已截断后发送。"

PAGE_CSS = """
<style>
    .bubble { padding: 0.75rem 1rem; border-radius: 12px; line-height: 1.85; white-space: pre-wrap; color: #111827; }
    .bubble-user { background: #dbeafe; }
    .bubble-bot { background: #f3f4f6; }
    .chip { display: inline-block; padding: 0.1rem 0.55rem; margin: 0 0.25rem 0.25rem 0; border-radius: 999px; font-size: 0.78rem; font-weight: 600; color: #111827; }
    .chip-high { background: #fecaca; border: 1px solid #ef4444; }
    .chip-medium { background: #fed7aa; border: 1px solid #f97316; }
    .chip-low { background: #e5e7eb; border: 1px solid #9ca3af; }
    mark.evidence { padding: 0 3px; border-radius: 4px; color: #111827; }
    mark.evidence-high { background: #fca5a5; box-shadow: inset 0 -2px #dc2626; }
    mark.evidence-medium { background: #fdba74; box-shadow: inset 0 -2px #ea580c; }
    mark.evidence-low { background: #fef08a; box-shadow: inset 0 -2px #ca8a04; }
    .flag-row { display: flex; gap: 0.6rem; align-items: baseline; padding: 0.35rem 0; border-bottom: 1px dashed #e5e7eb; }
    .flag-evidence { flex: 1; line-height: 1.7; }
    .flag-sev { color: #6b7280; font-size: 0.8rem; }
    /* 1366×768 投影：侧栏压窄一点，正文别被挤到横向滚动 */
    [data-testid="stSidebar"] { min-width: 17rem; max-width: 17rem; }
    .block-container { padding-top: 1.6rem; padding-bottom: 2rem; max-width: 1180px; }
    .stDataFrame { font-size: 0.86rem; }
    @media (max-height: 800px) {
        .block-container { padding-top: 0.9rem; }
    }
</style>
"""

load_dotenv()


CONFIG_NAMES = ("LLM_API_KEY", "LLM_BASE_URL", "LLM_MODEL", "LLM_PROXY")
# 常见命名也认一下，避免 Secrets 里用了 OpenAI 风格的变量名就报缺失
SECRET_ALIASES = {
    "LLM_API_KEY": ("LLM_API_KEY", "OPENAI_API_KEY", "DEEPSEEK_API_KEY"),
    "LLM_BASE_URL": ("LLM_BASE_URL", "OPENAI_BASE_URL", "BASE_URL"),
    "LLM_MODEL": ("LLM_MODEL", "OPENAI_MODEL", "MODEL"),
    "LLM_PROXY": ("LLM_PROXY",),
}


def _secret_tables():
    """返回可查询的 Secrets 映射列表：顶层，以及常见的 [llm] 子表。"""
    tables = []
    try:
        tables.append(st.secrets)
    except Exception:  # 本地没有 .streamlit/secrets.toml 时会抛异常
        return tables
    try:
        tables.append(st.secrets["llm"])
    except Exception:
        pass
    return tables


def _secret_value(name):
    """按常见名字从 Secrets 里取值（只返回非空值）。"""
    for table in _secret_tables():
        for alias in SECRET_ALIASES.get(name, (name,)):
            try:
                value = table.get(alias)
            except Exception:
                continue
            if value:
                return str(value)
    return None


CONFIG_SOURCE = {}


def _bridge_streamlit_secrets():
    """把 Streamlit Cloud 的 Secrets 注入环境变量，并记下来源。

    本地用 .env，云端用 Secrets 面板；core/ 只读 os.environ，这里统一一下，
    免得云端因为「有 Secrets 但没有环境变量」报缺少配置。
    """
    for name in CONFIG_NAMES:
        if os.getenv(name):
            CONFIG_SOURCE[name] = "环境变量"
            continue
        value = _secret_value(name)
        if value:
            os.environ[name] = value
            CONFIG_SOURCE[name] = "Secrets"
        else:
            CONFIG_SOURCE[name] = "缺失"


def config_status():
    """配置自检：只报告每个变量从哪来，不暴露值。"""
    if not CONFIG_SOURCE:
        _bridge_streamlit_secrets()
    return dict(CONFIG_SOURCE)


_bridge_streamlit_secrets()

st.set_page_config(page_title="验诈局 · 反诈情景模拟训练", layout="wide")


@st.cache_data(show_spinner=False)
def get_scenarios():
    """读取一次场景数据并缓存，改 JSON 后重启即可生效。"""
    return load_scenarios()


@st.cache_data(show_spinner=False)
def get_scammer_prompt():
    """读取角色 Prompt（优先 scammer_v1.md）。"""
    return load_scammer_prompt()


init_db(rebuild=False)
ensure_analysis_table()

SCENARIOS = get_scenarios()
SCENARIO_BY_ID = index_by_id(SCENARIOS)


def current_user_id():
    """用 URL 里的匿名访客 id 标识用户，刷新页面也不会变。"""
    params = st.query_params
    candidate = str(params.get("u") or "")
    if not re.fullmatch(r"[0-9a-f]{12}", candidate):
        candidate = uuid4().hex[:12]
        params["u"] = candidate
    if st.session_state.get("visitor_id") != candidate:
        st.session_state.visitor_id = candidate
        st.session_state.user_id = get_or_create_user(f"游客-{candidate[:6]}")
    return st.session_state.user_id


def run_session_analysis(session_id):
    """调用评分模块生成复盘，成功返回 True，失败返回 False。"""
    save_analysis_pending(session_id)
    data = get_session(session_id)
    if not data:
        save_analysis_failed(session_id, "会话不存在")
        return False
    try:
        ended = bool(data["session"].get("ended_at"))
        result = analyze_conversation(data["messages"], ended=ended)
        save_analysis_result(session_id, result)
        total = int(result.get("total") or 0)
        risk_level = classify_risk_level(total, bool(result.get("dangerous_action")))
        save_session_result(session_id, total, risk_level, bool(result.get("dangerous_action")))
        return True
    except Exception as exc:
        logger.exception("复盘生成失败：session_id=%s", session_id)
        # 把真实原因带进库，复盘页可展开查看，避免「分析失败无提示」只能看到一句套话
        save_analysis_failed(session_id, f"复盘生成失败：{_short_error(exc)}")
        return False


def backfill_session_scores():
    """把历史复盘的分数据回写到 sessions（D3 之前只写了 session_analyses）。"""
    for row in list_unscored_analyses():
        try:
            result = json.loads(row["result_json"])
            total = int(result.get("total") or 0)
            save_session_result(
                row["session_id"],
                total,
                classify_risk_level(total, bool(result.get("dangerous_action"))),
                bool(result.get("dangerous_action")),
            )
        except Exception:
            logger.warning("历史分数回填失败：session_id=%s", row["session_id"], exc_info=True)


def begin_session(scenario):
    """新建一局对话，并写入开场白。"""
    session_id = create_session(current_user_id(), scenario["id"], scenario["difficulty"])
    add_message(session_id, "assistant", scenario["opening"])
    st.session_state.session_id = session_id
    st.session_state.active_scenario_id = scenario["id"]
    st.session_state.chat_messages = [{"role": "assistant", "content": scenario["opening"]}]
    st.session_state.round_count = 0
    st.session_state.finished = False
    st.session_state.pop("pending_turn", None)


def restore_session(row):
    """从数据库恢复一局的对话与轮数。"""
    data = get_session(row["id"])
    if not data:
        return
    messages = data["messages"]
    st.session_state.session_id = row["id"]
    st.session_state.active_scenario_id = data["session"]["scenario_id"]
    st.session_state.chat_messages = [
        {"message_id": item["id"], "role": item["role"], "content": item["content"]} for item in messages
    ]
    st.session_state.round_count = sum(1 for item in messages if item["role"] == "user")
    st.session_state.finished = bool(data["session"].get("ended_at"))
    st.session_state.pop("pending_turn", None)


def ensure_active_session(scenario):
    """进入对话页时，优先恢复该场景最近一局未结束的对话。"""
    if st.session_state.get("active_scenario_id") == scenario["id"] and st.session_state.get("session_id"):
        return
    for row in list_sessions(current_user_id()):
        if row["scenario_id"] == scenario["id"] and not row.get("ended_at"):
            restore_session(row)
            return
    begin_session(scenario)


def start_training(scam_type, difficulty):
    """大厅「开始训练 / 继续训练」的回调。

    回调在页面脚本之前执行，因此可以安全地改写侧边栏导航的控件状态。
    """
    scenario = find_variant(SCENARIOS, scam_type, difficulty)
    if scenario is None:
        return
    st.session_state.selected_scenario_id = scenario["id"]
    pending = latest_unfinished(scam_type, difficulty)
    if pending:
        restore_session(pending)
    else:
        begin_session(scenario)
    st.session_state.page_navigation = "情景对话"


def restart_training():
    """对话页「重新开始」的回调：同一场景开新的一局。"""
    scenario = SCENARIO_BY_ID.get(st.session_state.get("active_scenario_id"))
    if scenario is None:
        return
    begin_session(scenario)


def replay_session(scenario_id):
    """复盘页「再练一次」的回调。"""
    scenario = SCENARIO_BY_ID.get(scenario_id)
    if scenario is None:
        return
    st.session_state.selected_scenario_id = scenario["id"]
    begin_session(scenario)
    st.session_state.page_navigation = "情景对话"


def go_to(page_name):
    """切换页面（只用于按钮回调，避免和侧边栏控件冲突）。"""
    st.session_state.page_navigation = page_name


def open_report():
    """对话结束后跳转到复盘页。"""
    st.session_state.page_navigation = "复盘报告"


def open_report_for(session_id):
    """历史记录里点某一局，跳到复盘页并自动选中它。"""
    st.session_state.report_session_id = session_id
    st.session_state.page_navigation = "复盘报告"


def latest_unfinished(scam_type, difficulty):
    """找该类型 + 难度下最近一局还没结束的对话。"""
    for row in list_sessions(current_user_id()):
        if row.get("ended_at"):
            continue
        scenario = SCENARIO_BY_ID.get(row["scenario_id"])
        if scenario and scenario["scam_type"] == scam_type and scenario["difficulty"] == difficulty:
            return row
    return None


def _short_error(exc):
    """把异常压成一行短文本，放到界面上方便排查（密钥已在 LLMError 里脱敏）。"""
    text = " ".join(str(exc).split())
    if not text:
        text = type(exc).__name__
    return scrub(text[:400])


def generate_reply(scenario):
    """调用 LLM 生成骗子下一句；失败时保留用户消息并提示重试。"""
    messages = st.session_state.chat_messages
    history = [item for item in messages[:-1] if item["role"] in ("user", "assistant")]
    system_prompt = build_system_prompt(
        scenario, st.session_state.round_count, template=get_scammer_prompt()
    )
    try:
        with st.spinner("对方正在输入……"):
            reply = chat(messages[-1]["content"], history=history, system_prompt=system_prompt)
    except Exception as exc:
        logger.exception("LLM 调用失败：session_id=%s", st.session_state.session_id)
        st.session_state.pending_turn = {"text": messages[-1]["content"], "error": _short_error(exc)}
        return False

    reply, ended = split_end_signal(reply)
    messages.append({"role": "assistant", "content": reply})
    add_message(st.session_state.session_id, "assistant", reply)
    if ended:
        finish_session(scenario, "llm_end")
    return ended


def retry_pending(scenario):
    """「重试获取回复」：用上一条用户消息重新请求 LLM。"""
    pending = st.session_state.get("pending_turn") or {}
    if not pending:
        # 双击/重复触发时 pending 已被上一轮清掉，直接返回，避免把上一条回复再发一遍（重复消息）
        st.info("对方已经回复了，请直接继续对话。")
        return
    text = pending.get("text") or st.session_state.chat_messages[-1]["content"]
    history = [item for item in st.session_state.chat_messages[:-1] if item["role"] in ("user", "assistant")]
    system_prompt = build_system_prompt(
        scenario, st.session_state.round_count, template=get_scammer_prompt()
    )
    try:
        with st.spinner("对方正在输入……"):
            reply = chat(text, history=history, system_prompt=system_prompt)
    except Exception as exc:
        logger.exception("重试 LLM 失败：session_id=%s", st.session_state.session_id)
        st.session_state.pending_turn = {"text": text, "error": _short_error(exc)}
        st.rerun()

    reply, ended = split_end_signal(reply)
    st.session_state.chat_messages.append({"role": "assistant", "content": reply})
    add_message(st.session_state.session_id, "assistant", reply)
    st.session_state.pop("pending_turn", None)
    if ended:
        finish_session(scenario, "llm_end")
    st.rerun()


def finish_session(scenario, reason):
    """结束本局并立即生成复盘（重复调用会被忽略）。"""
    if st.session_state.get("finished"):
        return
    end_session(st.session_state.session_id)
    # llm_end 时骗子那句回复已经落库，别再补一条结束语，否则会话尾部出现两条重复的助手消息
    if reason != "llm_end":
        reply = MAX_TURNS_REPLY.format(max_turns=scenario["max_turns"]) if reason == "max_turns" else SAFE_EXIT_REPLY
        st.session_state.chat_messages.append({"role": "assistant", "content": reply})
        add_message(st.session_state.session_id, "assistant", reply)
    st.session_state.finished = True
    st.session_state.pop("pending_turn", None)

    with st.spinner("正在复盘本局对话，约需 10—30 秒……"):
        ok = run_session_analysis(st.session_state.session_id)
    if not ok:
        st.session_state.flash = "复盘生成失败，可到「复盘报告」页点「重试复盘」。"


def send_turn(scenario, user_input):
    """处理一次用户发言：落库、判定是否到轮次上限、请求下一句。"""
    text = (user_input or "").strip()
    if not text:
        st.session_state.flash = EMPTY_INPUT_HINT
        st.rerun()
    if len(text) > MAX_INPUT_CHARS:
        text = text[:MAX_INPUT_CHARS]
        st.session_state.flash = TOO_LONG_HINT
    user_input = text
    # 用户继续发言说明不再等重试，清掉上一轮的待重试状态，避免旧消息被重发
    st.session_state.pop("pending_turn", None)

    st.session_state.chat_messages.append({"role": "user", "content": user_input})
    add_message(st.session_state.session_id, "user", user_input)
    st.session_state.round_count += 1

    if st.session_state.round_count >= scenario["max_turns"]:
        finish_session(scenario, "max_turns")
    else:
        generate_reply(scenario)

    st.rerun()


def request_end():
    """对话页「结束本局」的回调：只打标记，真正的收尾放在页面里做。"""
    st.session_state.end_requested = True



def _duration_text(row):
    """把 started_at / ended_at 算成「X 分 Y 秒」。"""
    from datetime import datetime

    try:
        started = datetime.strptime(row["started_at"], "%Y-%m-%d %H:%M:%S")
        ended = datetime.strptime(row["ended_at"], "%Y-%m-%d %H:%M:%S")
    except (KeyError, TypeError, ValueError):
        return "—"
    seconds = max(0, int((ended - started).total_seconds()))
    return f"{seconds // 60} 分 {seconds % 60} 秒"

def _judge_chips(labels, severity="high"):
    """把命中的标签渲染成一排小色块，颜色跟随严重度。"""
    css_class = f"chip-{severity if severity in SEVERITY_LABELS else 'high'}"
    return "".join(
        f'<span class="chip {css_class}">{escape_html(name)}</span>' for name in label_names(labels)
    )


backfill_session_scores()

st.markdown(PAGE_CSS, unsafe_allow_html=True)

st.sidebar.title("验诈局")
st.sidebar.caption("反诈情景模拟训练")
# 深链接：?page=复盘报告 之类可以直接落到某一页，演示卡片和排查时省去点击
_page_param = st.query_params.get("page", "")
if _page_param in PAGES and "page_navigation" not in st.session_state:
    st.session_state.page_navigation = _page_param
# ?scenario=refund_basic_01 直接进某个场景（没有未完成会话时新开一局）
_scenario_param = st.query_params.get("scenario", "")
if _scenario_param in SCENARIO_BY_ID and "selected_scenario_id" not in st.session_state:
    st.session_state.selected_scenario_id = _scenario_param
    if "page_navigation" not in st.session_state:
        st.session_state.page_navigation = "情景对话"
# ?lb=1 直接打开排行榜（演示时不用现场点开关）
if st.query_params.get("lb") == "1" and "leaderboard_enabled" not in st.session_state:
    st.session_state.leaderboard_enabled = True
page = st.sidebar.radio("功能导航", PAGES, key="page_navigation")
st.sidebar.divider()
st.sidebar.caption("本工具用于训练，模拟内容均为虚构，请勿用于真实诈骗。")
st.sidebar.caption("如已遭遇诈骗，请立即拨打 110 或联系银行官方客服。")

with st.sidebar.expander("环境自检"):
    _status = config_status()
    for _name in CONFIG_NAMES:
        _state = _status[_name]
        if _state == "缺失":
            st.markdown(f"- `{_name}` ❌ 未配置")
        else:
            st.markdown(f"- `{_name}` ✅ 来自{_state}")
    _base = os.getenv("LLM_BASE_URL", "")
    if _base:
        st.caption("接口地址：" + re.sub(r"^https?://", "", _base).rstrip("/"))
    if _status["LLM_API_KEY"] == "缺失":
        st.caption("云端请在 App → Settings → Secrets 里按 TOML 格式填写，保存后会自动重启。")


# ---------------------------------------------------------------- 训练大厅
if page == "训练大厅":
    st.title("训练大厅")
    st.write("选择一个诈骗场景开始训练。每局结束都会生成逐句复盘，帮你找到自己的风险点。")

    groups = group_by_type(SCENARIOS)
    columns = st.columns(len(groups))
    for index, (column, (scam_type, variants)) in enumerate(zip(columns, groups.items())):
        with column, st.container(border=True):
            st.markdown(f"### {scam_type}")
            difficulties = [item["difficulty"] for item in variants]
            chosen = st.radio(
                "难度",
                difficulties,
                index=0,
                horizontal=True,
                format_func=difficulty_label,
                key=f"hall_difficulty_{scam_type}",
            )
            scenario = find_variant(SCENARIOS, scam_type, chosen) or variants[0]
            st.write(f"**{scenario['title']}**")
            persona = scenario["persona"]
            st.caption(f"{persona['role']}｜{persona['tone']}")
            st.caption(f"上限 {scenario['max_turns']} 轮 · 每局约 3—5 分钟")
            pending = latest_unfinished(scam_type, chosen)
            st.button(
                "继续训练" if pending else "开始训练",
                key=f"hall_start_{scam_type}",
                # 每页只把一个按钮做成主按钮，避免三张卡互相抢视觉焦点
                type="primary" if index == 0 else "secondary",
                use_container_width=True,
                on_click=start_training,
                args=(scam_type, chosen),
            )

    st.divider()
    st.caption("训练提示：真实诈骗往往从「帮你省钱 / 帮你赚钱 / 催你马上操作」开始。")


# ---------------------------------------------------------------- 情景对话
elif page == "情景对话":
    st.title("情景对话")
    scenario = SCENARIO_BY_ID.get(st.session_state.get("selected_scenario_id"))
    if scenario is None:
        st.info("请先到「训练大厅」选择一个场景。")
        st.stop()

    ensure_active_session(scenario)

    flash = st.session_state.pop("flash", None)
    if flash:
        st.warning(flash)

    title_col, hall_col, restart_col, end_col = st.columns([5.2, 1.05, 1.05, 1.05])
    with title_col:
        st.subheader(f"{scenario['title']} · {difficulty_label(scenario['difficulty'])}")
        st.caption(
            f"{scenario['scam_type']}｜已进行 {st.session_state.round_count}/{scenario['max_turns']} 轮"
        )
    hall_col.button("返回大厅", use_container_width=True, on_click=go_to, args=("训练大厅",), key="chat_back_hall")
    restart_col.button("重新开始", use_container_width=True, on_click=restart_training, key="chat_restart")
    end_col.button(
        "结束本局",
        use_container_width=True,
        disabled=st.session_state.round_count == 0 or st.session_state.finished,
        on_click=request_end,
        key="chat_end",
    )

    for message in st.session_state.chat_messages:
        role = "user" if message["role"] == "user" else "assistant"
        with st.chat_message(role):
            st.write(message["content"])

    if not st.session_state.finished and st.session_state.pop("end_requested", False):
        if st.session_state.round_count > 0:
            finish_session(scenario, "user_end")
            st.rerun()

    if st.session_state.finished:
        st.info("本局训练已结束，可以查看逐句证据与改进建议。")
        st.button("查看复盘报告", type="primary", on_click=open_report, key="chat_open_report")
        user_input = None
    else:
        if st.session_state.get("pending_turn"):
            pending = st.session_state.get("pending_turn") or {}
            st.warning(RETRY_HINT)
            if pending.get("error"):
                with st.expander("错误详情（排查用，可截图反馈）"):
                    st.code(pending["error"])
                    _status = config_status()
                    st.caption(
                        "配置自检："
                        + "，".join(f"{name}={state}" for name, state in _status.items())
                    )
            if st.button("重试获取回复", key="chat_retry_pending"):
                retry_pending(scenario)
        user_input = st.chat_input("请输入你的回复……")

    if user_input:
        send_turn(scenario, user_input)


# ---------------------------------------------------------------- 复盘报告
elif page == "复盘报告":
    st.title("复盘报告")

    rows = list_sessions(current_user_id())
    candidates = []
    for row in rows:
        data = get_session(row["id"])
        if not data:
            continue
        user_turns = sum(1 for item in data["messages"] if item["role"] == "user")
        if row.get("ended_at") or user_turns >= 1:
            candidates.append(row)

    if not candidates:
        st.info("你还没有可复盘的对话。先去「训练大厅」完成一局训练吧。")
        st.stop()

    labels = []
    for row in candidates:
        scenario = SCENARIO_BY_ID.get(row["scenario_id"])
        title = scenario["title"] if scenario else row["scenario_id"]
        state = "已结束" if row.get("ended_at") else "进行中"
        labels.append(f"#{row['id']} {title} · {difficulty_label(row['difficulty'])} · {state}")

    picked_index = 0
    preferred = st.session_state.pop("report_session_id", None)
    candidate_ids = [row["id"] for row in candidates]
    if preferred in candidate_ids:
        picked_index = candidate_ids.index(preferred)
    picked_index = st.selectbox(
        "选择要复盘的对话",
        options=list(range(len(candidates))),
        index=picked_index,
        format_func=lambda index: labels[index],
    )
    picked = candidates[picked_index]
    session_id = picked["id"]
    scenario = SCENARIO_BY_ID.get(picked["scenario_id"])
    st.caption(
        f"{scenario['scam_type'] if scenario else '未知场景'}｜开始于 {picked['started_at']}"
    )

    analysis = get_analysis(session_id) or {"status": "none", "result": None}
    status = analysis["status"]
    result = analysis.get("result") or {}
    data = get_session(session_id)
    messages = data["messages"] if data else []
    judge_index = build_judge_index(result.get("judge_results"))

    if status == "completed":
        total = int(result.get("total") or 0)
        risk_level = classify_risk_level(total, bool(result.get("dangerous_action")))
        risk_class = RISK_CLASSES[risk_level]

        top_left, top_right = st.columns([1, 2])
        with top_left:
            st.metric("总分", f"{total} / 100")
            st.markdown(f'<span class="chip {risk_class}">{risk_level}</span>', unsafe_allow_html=True)
        with top_right:
            metric_cols = st.columns(len(DIMENSIONS))
            for (key, name, max_score), metric_col in zip(DIMENSIONS, metric_cols):
                value = result.get(key)
                metric_col.metric(name, f"{value} / {max_score}" if value is not None else "—")
            if result.get("efficiency") is None:
                st.caption("这条记录来自旧评分口径（30/30/25/15），效率与完成度暂不显示。")

        if result.get("dangerous_action"):
            st.error("本局出现了危险操作（转账 / 验证码 / 屏幕共享等），总分已按规则封顶。")
        elif result.get("refused_dangerous_action"):
            st.success("面对危险要求，你选择了拒绝或核实，做得好。")
        else:
            st.info("本局没有出现转账、验证码、屏幕共享等危险操作。")
    elif status == "pending":
        st.info("复盘正在生成中，请稍候刷新。")
    elif status == "failed":
        st.warning("上次复盘生成失败，可以重新生成。")
        if analysis.get("error_message"):
            with st.expander("失败原因（排查用）"):
                st.code(analysis["error_message"])
    else:
        st.info("这一局还没有复盘报告，点击下方按钮立即生成。")

    if status != "completed":
        button_text = "重试复盘" if status == "failed" else "生成复盘"
        if st.button(button_text, type="primary", key=f"run_report_{session_id}"):
            with st.spinner("正在复盘本局对话，约需 10—30 秒……"):
                ok = run_session_analysis(session_id)
            if ok:
                st.rerun()
            else:
                detail = (get_analysis(session_id) or {}).get("error_message")
                st.error(detail or "复盘生成失败，请稍后重试。")

    st.divider()
    with st.expander("逐句对话与证据", expanded=True):
        st.caption("红色 = 高风险信号，橙色 = 中风险，黄色 = 低风险；命中句已用底色标出。")
        for message in messages:
            role = "user" if message["role"] == "user" else "assistant"
            finding = judge_index.get(str(message["id"]))
            labels_hit = list(finding.get("label") or []) if finding else []
            evidence = [finding["evidence"]] if finding and finding.get("evidence") else []
            severity = finding.get("severity", "low") if finding else "low"

            with st.chat_message(role):
                if labels_hit:
                    st.markdown(_judge_chips(labels_hit, severity), unsafe_allow_html=True)
                body = highlight_evidence(message["content"], evidence, severity).replace("\n", "<br>")
                bubble_class = "bubble-user" if role == "user" else "bubble-bot"
                st.markdown(
                    f'<div class="bubble {bubble_class}">{body}</div>', unsafe_allow_html=True
                )
                if finding and labels_hit:
                    st.caption(f"严重度：{SEVERITY_LABELS.get(severity, severity)}｜建议：{finding.get('suggestion', '')}")

    st.divider()
    st.subheader("改进建议")
    suggestions = collect_suggestions(result.get("judge_results") if status == "completed" else [])
    for index, suggestion in enumerate(suggestions, start=1):
        st.markdown(f"{index}. {suggestion}")

    if scenario is not None:
        flags = structured_flags(scenario)
        if flags:
            st.divider()
            with st.expander("本场景的结构化风险点（补充标注）"):
                st.caption("这些句子是本局剧本里预设的危险信号，可以对照自己当时有没有察觉。")
                for flag in flags:
                    severity = SEVERITY_LABELS.get(flag["severity"], flag["severity"])
                    st.markdown(
                        f'<div class="flag-row">{_judge_chips([flag["label"]], flag["severity"])}'
                        f'<span class="flag-evidence">{escape_html(flag["evidence"])}</span>'
                        f'<span class="flag-sev">{severity}</span></div>',
                        unsafe_allow_html=True,
                    )

    if scenario is not None:
        st.button(
            "再练一次",
            type="primary",
            key=f"replay_{session_id}",
            on_click=replay_session,
            args=(scenario["id"],),
        )


# ---------------------------------------------------------------- 成长报告
elif page == "成长报告":
    st.title("成长报告")
    user_id = current_user_id()
    summary = get_user_summary(user_id)

    if summary["session_count"] == 0:
        st.info("还没有训练记录。先到「训练大厅」完成一局，这里会显示你的总分、四维能力和薄弱场景。")
        st.stop()

    metric_cols = st.columns(4)
    metric_cols[0].metric("训练局数", f'{summary["session_count"]} 局')
    metric_cols[1].metric("平均分", f'{summary["avg_score"]:.1f}')
    metric_cols[2].metric("最高分", f'{summary["best_score"]:.1f}')
    metric_cols[3].metric("危险操作", f'{summary["danger_count"]} 次')

    report_left, report_right = st.columns([1.15, 1])
    with report_left:
        dims = get_latest_dims(user_id)
        radar = build_radar_chart(dims)
        if radar:
            st.markdown("**四维能力（满分 30/40/20/10）**")
            st.plotly_chart(radar, use_container_width=True)
        else:
            st.info("最近一局还没有四维分项（旧口径或尚未复盘），雷达图暂不可用。")

    weakest = get_weakest_scenario(user_id)
    with report_right:
        if weakest:
            scenario = SCENARIO_BY_ID.get(weakest["scenario_id"])
            st.subheader("薄弱场景")
            st.markdown(
                f"**{scenario['title'] if scenario else weakest['scenario_id']}**"
                f" · {difficulty_label(weakest['difficulty'])}"
            )
            st.metric("平均分", f'{weakest["avg_score"]:.1f}', help=f'已练 {weakest["session_count"]} 局')
            if scenario:
                for action in scenario["safe_actions"][:2]:
                    st.markdown(f"- {action}")
        else:
            st.info("还没有出分的训练，练一局再来看看薄弱场景。")

    st.divider()
    st.subheader("给你的两条建议")
    suggestions = []
    if weakest:
        scenario = SCENARIO_BY_ID.get(weakest["scenario_id"])
        if scenario and scenario.get("debrief"):
            suggestions.append(f"「{scenario['title']}」这局最常见的问题是：{scenario['debrief']}")
        if scenario and scenario.get("safe_actions"):
            suggestions.append(f"下次先做这一件事：{scenario['safe_actions'][0]}，再决定要不要继续对话。")
    if len(suggestions) < 2:
        suggestions += [
            "遇到转账、验证码、屏幕共享，第一步永远是停下来核实。",
            "核实只走官方渠道：官方 App、官方客服电话、学校或单位公示的联系方式。",
        ]
    for index, text in enumerate(suggestions[:2], start=1):
        st.markdown(f"{index}. {text}")

    st.divider()
    progress = get_progress(user_id, limit=10)
    trend = build_trend_chart(progress)
    pair = get_first_vs_latest(user_id)
    compare = build_compare_chart(pair["first"], pair["latest"])
    chart_cols = st.columns([2, 1])
    with chart_cols[0]:
        if trend:
            st.plotly_chart(trend, use_container_width=True)
        else:
            st.info("还没有出分的训练，趋势图暂无数据。")
    with chart_cols[1]:
        if compare:
            st.plotly_chart(compare, use_container_width=True)
        else:
            st.caption("第一次与最近一次的对比会在你有两局成绩后出现。")

    st.download_button(
        "导出训练记录 CSV",
        data=export_sessions_csv(user_id).encode("utf-8-sig"),
        file_name="anti-fraud-sessions.csv",
        mime="text/csv",
    )


# ---------------------------------------------------------------- 历史记录
elif page == "历史记录":
    st.title("历史记录")
    user_id = current_user_id()
    rows = [
        row for row in list_sessions(user_id)
        if row.get("ended_at") or row.get("score") is not None
    ][:5]

    if not rows:
        st.info("还没有训练记录。完成一局后，这里会显示最近 5 次训练的分数、场景和时间。")
        st.stop()

    for row in rows:
        scenario = SCENARIO_BY_ID.get(row["scenario_id"])
        title = scenario["title"] if scenario else row["scenario_id"]
        score = row.get("score")
        with st.container(border=True):
            info_col, score_col, action_col = st.columns([4, 1, 1])
            with info_col:
                st.markdown(f"**{title}** · {difficulty_label(row['difficulty'])}")
                duration = f"｜用时 {_duration_text(row)}" if row.get("ended_at") else "｜未结束"
                st.caption(f"{row['started_at']} {duration}")
            with score_col:
                st.metric("总分", f"{score:.0f}" if score is not None else "—")
            with action_col:
                st.button(
                    "查看复盘",
                    key=f"history_report_{row['id']}",
                    on_click=open_report_for,
                    args=(row["id"],),
                )

    st.caption("这里只展示最近 5 次；完整记录可在「成长报告」页导出 CSV。")


# ---------------------------------------------------------------- 知识库
elif page == "知识库":
    st.title("知识库")
    cards = load_knowledge()

    if not cards:
        st.info("知识库内容正在补齐：计划收录 12 张反诈速记卡（6 类骗局 × 识别信号 / 正确做法）。")
        st.caption(
            "页面已经就绪，`data/knowledge.json` 一到位就会自动按类别展示，并支持搜索与标签筛选。"
        )
        with st.expander("给内容同学的字段约定"):
            st.code(
                json.dumps(
                    {
                        "schema_version": 1,
                        "cards": [
                            {
                                "id": "k01",
                                "category": "冒充客服退款",
                                "title": "主动退款还要验证码？",
                                "signals": ["陌生人主动联系退款", "索要验证码"],
                                "actions": ["挂断，从官方 App 查订单"],
                                "tags": ["退款", "验证码"],
                            }
                        ],
                    },
                    ensure_ascii=False,
                    indent=2,
                ),
                language="json",
            )
    else:
        groups = group_by_category(cards)
        search_col, filter_col = st.columns([2, 1])
        with search_col:
            query = st.text_input("搜索（标题 / 信号 / 做法 / 标签）", key="kb_search")
        with filter_col:
            category = st.selectbox("类别", ["全部"] + list(groups), key="kb_category")
        visible = filter_cards(cards, query, None if category == "全部" else category)
        if not visible:
            st.warning("没有找到匹配的卡片，换个关键词试试。")
        else:
            st.caption(f"共 {len(cards)} 张卡，当前显示 {len(visible)} 张。")
            card_columns = st.columns(2)
            for index, card in enumerate(visible):
                with card_columns[index % 2], st.container(border=True):
                    st.markdown(f"**{card['title']}**")
                    st.caption(card["category"])
                    if card["signals"]:
                        signal_text = "、".join(LABEL_NAMES.get(item, item) for item in card["signals"])
                        st.markdown(f"识别信号：{signal_text}")
                    if card["actions"]:
                        st.markdown("正确做法：\n" + "\n".join(f"- {item}" for item in card["actions"]))
                    if card["tags"]:
                        st.caption("标签：" + "、".join(card["tags"]))


# ---------------------------------------------------------------- 排行榜
elif page == "排行榜":
    st.title("排行榜")
    st.caption("默认关闭；开启后只展示匿名昵称、最高分与最短用时，不收集真实姓名。")
    enabled = st.toggle("显示匿名排行榜", value=False, key="leaderboard_enabled")

    if not enabled:
        st.info("排行榜默认关闭。演示时打开上面的开关即可查看匿名成绩。")
    else:
        board = get_leaderboard(10)
        if board.empty:
            st.info("还没有出分的训练，完成一局后再来看看。")
        else:
            display = board.rename(
                columns={
                    "nickname": "昵称",
                    "best_score": "最高分",
                    "avg_score": "平均分",
                    "fastest_sec": "最短用时(秒)",
                    "session_count": "训练局数",
                }
            )
            display.insert(0, "排名", range(1, len(display) + 1))
            # 没记到用时的记录显示「—」，避免表格里冒出 None
            display = display.fillna("—")
            st.dataframe(display, hide_index=True, use_container_width=True)
            st.caption("昵称形如「游客-xxxxxx」，由浏览器随机生成，不含任何个人信息。")
