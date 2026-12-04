# -*- coding: utf-8 -*-

"""分析层：个人报告、历史、排行榜与图表。

对外 API 与 C 线（feat/c-data 的 core/analytics.py）保持一致：
get_user_summary / get_scenario_breakdown / get_progress /
build_trend_chart / build_scenario_bar。在此基础上增加了个人的
薄弱场景、首末对比、四维雷达、匿名排行榜与 CSV 导出。

数据只读 sessions / analyses 两张表：分数在复盘完成时由
db.save_session_result 回写到 sessions，四维分项来自
analyses.result_json（30/40/20/10 口径）。

"""

from __future__ import annotations

from typing import Any, Dict, List, Optional

import pandas as pd
import plotly.graph_objects as go
import plotly.express as px

from core.db import get_conn


# 统一配色（控制在 3 色，和页面主色一致）

COLORS = {
    "primary": "#2E8B8B",
    "secondary": "#F2A65A",
    "muted": "#8D99AE",
}

CHART_FONT = dict(size=14)


DIMENSIONS = (
    ("risk_recognition", "风险识别", 30),
    ("safety_decision", "安全应对", 40),
    ("efficiency", "响应效率", 20),
    ("completion", "场景完成", 10),
)

# 雷达图四个角只能放两字，否则 1366 宽的两栏布局会被裁掉；完整名字放页面标题里
RADAR_LABELS = {
    "risk_recognition": "识别",
    "safety_decision": "应对",
    "efficiency": "效率",
    "completion": "完成",
}


def _query(sql: str, params: tuple = ()) -> pd.DataFrame:
    """执行只读查询，返回 DataFrame。"""
    conn = get_conn()
    try:
        return pd.read_sql_query(sql, conn, params=params)
    finally:
        conn.close()


def get_user_summary(user_id: Optional[int] = None) -> Dict[str, Any]:
    """训练汇总：局数、平均分、最高分、危险操作次数、总时长（分钟）。"""
    where = "" if user_id is None else "WHERE user_id = ?"
    params = () if user_id is None else (user_id,)
    row = _query(
        f"""
        SELECT
            COUNT(*) AS session_count,
            AVG(score) AS avg_score,
            MAX(score) AS best_score,
            SUM(COALESCE(dangerous_action, 0)) AS danger_count,
            SUM(
                CASE WHEN ended_at IS NOT NULL
                     THEN (julianday(ended_at) - julianday(started_at)) * 1440
                     ELSE 0 END
            ) AS total_minutes
        FROM sessions
        {where}
        """,
        params,
    )
    summary = row.iloc[0].to_dict() if not row.empty else {}
    return {
        "session_count": int(summary.get("session_count") or 0),
        "avg_score": round(float(summary.get("avg_score") or 0), 1),
        "best_score": round(float(summary.get("best_score") or 0), 1),
        "danger_count": int(summary.get("danger_count") or 0),
        "total_minutes": round(float(summary.get("total_minutes") or 0), 1),
    }


def get_scenario_breakdown(user_id: Optional[int] = None) -> pd.DataFrame:
    """各场景（按 场景 + 难度）的平均分与局数，用于薄弱场景与柱状图。"""
    where = "WHERE score IS NOT NULL" if user_id is None else "WHERE score IS NOT NULL AND user_id = ?"
    params = () if user_id is None else (user_id,)
    df = _query(
        f"""
        SELECT
            COALESCE(scenario_id, '未指定场景') AS scenario_id,
            COALESCE(difficulty, '') AS difficulty,
            ROUND(AVG(score), 1) AS avg_score,
            MAX(score) AS best_score,
            COUNT(*) AS session_count
        FROM sessions
        {where}
        GROUP BY scenario_id, difficulty
        ORDER BY avg_score ASC
        """,
        params,
    )
    if df.empty:
        return pd.DataFrame(
            columns=["scenario_name", "scenario_id", "difficulty", "avg_score", "best_score", "session_count"]
        )
    # scenario_name 是 C 线柱状图使用的列名，这里作为 scenario_id 的别名保留
    df["scenario_name"] = df["scenario_id"]
    return df


def get_weakest_scenario(user_id: Optional[int] = None) -> Optional[Dict[str, Any]]:
    """平均分最低、且至少练过 1 局的场景；没有数据返回 None。"""
    breakdown = get_scenario_breakdown(user_id)
    if breakdown.empty:
        return None
    row = breakdown.iloc[0].to_dict()
    row["session_count"] = int(row["session_count"])
    return row


def get_progress(user_id: Optional[int] = None, limit: int = 5) -> pd.DataFrame:
    """最近若干次已出分训练，按时间正序返回（给趋势图）。"""
    where = "WHERE score IS NOT NULL" if user_id is None else "WHERE score IS NOT NULL AND user_id = ?"
    params: tuple = (limit,) if user_id is None else (user_id, limit)
    df = _query(
        f"""
        SELECT id, scenario_id, difficulty, started_at, ended_at, score,
               risk_level, dangerous_action
        FROM sessions
        {where}
        ORDER BY id DESC
        LIMIT ?
        """,
        params,
    )
    if df.empty:
        return df
    return df.sort_values("id").reset_index(drop=True)


def get_first_vs_latest(user_id: Optional[int] = None) -> Dict[str, Optional[float]]:
    """第一次与最近一次出分的对比。"""
    progress = get_progress(user_id, limit=1000)
    if progress.empty:
        return {"first": None, "latest": None, "delta": None}
    first = float(progress.iloc[0]["score"])
    latest = float(progress.iloc[-1]["score"])
    return {"first": first, "latest": latest, "delta": round(latest - first, 1)}


def get_latest_dims(user_id: Optional[int] = None) -> Optional[Dict[str, int]]:
    """最近一次已完成复盘的四维分项。"""
    where = "" if user_id is None else "AND s.user_id = ?"
    params = () if user_id is None else (user_id,)
    df = _query(
        f"""
        SELECT sa.result_json
        FROM analyses sa
        JOIN sessions s ON s.id = sa.session_id
        WHERE sa.status = 'completed' AND sa.result_json IS NOT NULL {where}
        ORDER BY s.id DESC
        LIMIT 1
        """,
        params,
    )
    if df.empty:
        return None
    import json

    try:
        result = json.loads(df.iloc[0]["result_json"])
    except (TypeError, ValueError):
        return None
    dims = {}
    for key, _, _ in DIMENSIONS:
        value = result.get(key)
        if value is None:
            return None  # 旧口径的数据缺维度，宁可不画雷达图
        dims[key] = int(value)
    return dims


def get_leaderboard(limit: int = 10) -> pd.DataFrame:
    """匿名排行榜：昵称（游客-xxxxxx）、最高分、最短用时（秒）。

    只统计已出分的训练；昵称本身是匿名的，页面不会再显示任何真实姓名。
    """
    df = _query(
        """
        SELECT
            u.nickname AS nickname,
            MAX(s.score) AS best_score,
            ROUND(AVG(s.score), 1) AS avg_score,
            MIN(
                CASE WHEN s.ended_at IS NOT NULL
                     THEN (julianday(s.ended_at) - julianday(s.started_at)) * 86400
                     END
            ) AS fastest_sec,
            COUNT(*) AS session_count
        FROM sessions s
        JOIN users u ON u.id = s.user_id
        WHERE s.score IS NOT NULL
          AND (u.nickname LIKE '游客-%' OR u.nickname LIKE '演示用户%')
        GROUP BY s.user_id
        ORDER BY best_score DESC, fastest_sec ASC, session_count DESC
        LIMIT ?
        """,
        (limit,),
    )
    if df.empty:
        return pd.DataFrame(columns=["nickname", "best_score", "avg_score", "fastest_sec", "session_count"])
    df["fastest_sec"] = df["fastest_sec"].apply(
        lambda value: None if pd.isna(value) else int(round(value))
    )
    return df


def export_sessions_csv(user_id: Optional[int] = None) -> str:
    """导出训练记录 CSV（给 D4「导出 CSV」用）。"""
    where = "" if user_id is None else "WHERE user_id = ?"
    params = () if user_id is None else (user_id,)
    df = _query(
        f"""
        SELECT id AS 局号, scenario_id AS 场景, difficulty AS 难度,
               started_at AS 开始时间, ended_at AS 结束时间,
               score AS 总分, risk_level AS 风险等级, dangerous_action AS 危险操作
        FROM sessions
        {where}
        ORDER BY id DESC
        """,
        params,
    )
    return df.to_csv(index=False)


# ---------------------------------------------------------------- 图表

def build_trend_chart(progress: pd.DataFrame) -> Optional[go.Figure]:
    """最近训练总分趋势。"""
    if progress is None or progress.empty:
        return None

    fig = px.line(
        progress,
        x="started_at",
        y="score",

        markers=True,
        title="最近训练总分",
        color_discrete_sequence=[COLORS["primary"]],
    )
    fig.update_layout(font=CHART_FONT, margin=dict(l=30, r=30, t=50, b=30), yaxis_range=[0, 100])
    return fig


def build_scenario_bar(breakdown: pd.DataFrame, titles: Optional[Dict[str, str]] = None) -> Optional[go.Figure]:
    """各场景平均分柱状图。"""
    if breakdown is None or breakdown.empty:
        return None
    data = breakdown.copy()
    if "scenario_name" in data.columns:
        data["label"] = data["scenario_name"]
    data["label"] = data.apply(
        lambda row: (titles or {}).get(row["scenario_id"], row["scenario_id"]), axis=1
    )
    fig = px.bar(
        data,
        x="label",
        y="avg_score",
        title="各场景平均分",
        color_discrete_sequence=[COLORS["primary"]],
        text="avg_score",
    )
    fig.update_traces(textposition="outside")

    fig.update_layout(
        showlegend=False,
        font=CHART_FONT,
        margin=dict(l=30, r=30, t=50, b=30),

        yaxis_range=[0, 100],
    )
    return fig


def build_radar_chart(dims: Dict[str, int]) -> Optional[go.Figure]:
    """四维能力雷达：识别 30 / 应对 40 / 效率 20 / 完成 10。"""
    if not dims:
        return None
    categories = [RADAR_LABELS[key] for key, _, _ in DIMENSIONS]
    values = [dims.get(key, 0) for key, _, _ in DIMENSIONS]
    maxima = [max_score for _, _, max_score in DIMENSIONS]
    fig = go.Figure(
        go.Scatterpolar(
            r=values,
            theta=categories,
            fill="toself",
            name="最近一次",
            line_color=COLORS["primary"],
        )
    )
    fig.update_layout(
        polar=dict(
            radialaxis=dict(
                visible=True, range=[0, 40], tickvals=[10, 20, 30, 40], tickfont=dict(size=10)
            ),
            angularaxis=dict(tickfont=dict(size=12)),
        ),
        showlegend=False,
        font=CHART_FONT,
        margin=dict(l=44, r=44, t=24, b=24),
        height=340,
    )
    fig.update_traces(fillcolor="rgba(46,139,139,0.25)")
    return fig


def build_compare_chart(first: Optional[float], latest: Optional[float]) -> Optional[go.Figure]:
    """第一次 vs 最近一次。"""
    if first is None or latest is None:
        return None
    fig = go.Figure(
        go.Bar(
            x=["第一次", "最近一次"],
            y=[first, latest],
            marker_color=[COLORS["muted"], COLORS["primary"]],
            text=[first, latest],
            textposition="outside",
        )
    )
    fig.update_layout(
        title="第一次 vs 最近一次",
        font=CHART_FONT,
        margin=dict(l=30, r=30, t=50, b=30),
        yaxis_range=[0, 100],
        showlegend=False,
    )

    return fig
