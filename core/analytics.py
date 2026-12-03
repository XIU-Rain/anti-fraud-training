# -*- coding: utf-8 -*-
"""分析层：用户汇总、场景拆解、训练进度与图表。

数据来源：users / sessions / messages
当前数据库没有保存评分四维分项，因此不编造四维数据。
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional

import pandas as pd
import plotly.graph_objects as go
import plotly.express as px

from core.db import get_conn


# ========== 统一配色（控制在 3 色） ==========
COLORS = {
    "primary": "#2E8B8B",
    "secondary": "#F2A65A",
    "muted": "#8D99AE",
}

CHART_FONT = dict(size=14)


def _rows_to_dicts(rows) -> List[Dict[str, Any]]:
    """把 sqlite Row 列表转成字典列表。"""
    return [dict(r) for r in rows]


# ========== 1. 用户汇总 ==========
def get_user_summary(user_id: Optional[int] = None) -> Dict[str, Any]:
    """获取训练汇总。

    user_id=None 时统计全部用户。
    """
    conn = get_conn()

    if user_id is None:
        row = conn.execute(
            """
            SELECT
                COUNT(*) AS session_count,
                AVG(score) AS avg_score,
                MAX(score) AS best_score,
                SUM(COALESCE(dangerous_action, 0)) AS danger_count
            FROM sessions
            """
        ).fetchone()
    else:
        row = conn.execute(
            """
            SELECT
                COUNT(*) AS session_count,
                AVG(score) AS avg_score,
                MAX(score) AS best_score,
                SUM(COALESCE(dangerous_action, 0)) AS danger_count
            FROM sessions
            WHERE user_id = ?
            """,
            (user_id,),
        ).fetchone()

    conn.close()

    summary = dict(row) if row else {}

    # 空数据兜底
    summary.setdefault("session_count", 0)
    summary.setdefault("avg_score", 0.0)
    summary.setdefault("best_score", 0.0)
    summary.setdefault("danger_count", 0)

    return summary


# ========== 2. 场景拆解 ==========
def get_scenario_breakdown(user_id: Optional[int] = None) -> pd.DataFrame:
    """各场景平均分，给柱状图使用。"""
    conn = get_conn()

    if user_id is None:
        df = pd.read_sql_query(
            """
            SELECT
                COALESCE(scenario_id, '未指定场景') AS scenario_name,
                AVG(score) AS avg_score,
                COUNT(*) AS session_count
            FROM sessions
            GROUP BY scenario_id
            ORDER BY avg_score DESC
            """,
            conn,
        )
    else:
        df = pd.read_sql_query(
            """
            SELECT
                COALESCE(scenario_id, '未指定场景') AS scenario_name,
                AVG(score) AS avg_score,
                COUNT(*) AS session_count
            FROM sessions
            WHERE user_id = ?
            GROUP BY scenario_id
            ORDER BY avg_score DESC
            """,
            conn,
            params=(user_id,),
        )

    conn.close()

    if df.empty:
        return pd.DataFrame(
            columns=["scenario_name", "avg_score", "session_count"]
        )

    return df


# ========== 3. 训练进度 ==========
def get_progress(user_id: Optional[int] = None, limit: int = 5) -> pd.DataFrame:
    """获取最近若干次训练记录，给趋势图使用。"""
    conn = get_conn()

    if user_id is None:
        df = pd.read_sql_query(
            """
            SELECT
                id,
                scenario_id,
                started_at,
                score,
                dangerous_action,
                risk_level
            FROM sessions
            ORDER BY id DESC
            LIMIT ?
            """,
            conn,
            params=(limit,),
        )
    else:
        df = pd.read_sql_query(
            """
            SELECT
                id,
                scenario_id,
                started_at,
                score,
                dangerous_action,
                risk_level
            FROM sessions
            WHERE user_id = ?
            ORDER BY id DESC
            LIMIT ?
            """,
            conn,
            params=(user_id, limit),
        )

    conn.close()

    if df.empty:
        return pd.DataFrame(
            columns=[
                "id",
                "scenario_id",
                "started_at",
                "score",
                "dangerous_action",
                "risk_level",
            ]
        )

    # 趋势图按时间从早到晚
    df = df.sort_values("id")
    return df


# ========== 图表：趋势图 ==========
def build_trend_chart(progress: pd.DataFrame) -> Optional[go.Figure]:
    """最近训练总分趋势。"""
    if progress is None or progress.empty:
        return None

    fig = px.line(
        progress,
        x="started_at",
        y="score",
        title="最近训练趋势",
        markers=True,
        color_discrete_sequence=[COLORS["primary"]],
    )

    fig.update_layout(
        font=CHART_FONT,
        margin=dict(l=30, r=30, t=50, b=30),
    )

    return fig


# ========== 图表：场景柱状图 ==========
def build_scenario_bar(breakdown: pd.DataFrame) -> Optional[go.Figure]:
    """各场景平均分柱状图。"""
    if breakdown is None or breakdown.empty:
        return None

    fig = px.bar(
        breakdown,
        x="scenario_name",
        y="avg_score",
        title="各场景平均分",
        color="scenario_name",
        color_discrete_sequence=[
            COLORS["primary"],
            COLORS["secondary"],
            COLORS["muted"],
        ],
    )

    fig.update_layout(
        showlegend=False,
        font=CHART_FONT,
        margin=dict(l=30, r=30, t=50, b=30),
    )

    return fig
