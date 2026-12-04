# -*- coding: utf-8 -*-
"""与 C 线（feat/c-data）analytics 的接口契约。"""

import pandas as pd
import pytest

from core import analytics, db


@pytest.fixture()
def seeded(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "DB_PATH", str(tmp_path / "test.db"))
    db.init_db(rebuild=True)
    user_id = db.get_or_create_user("游客-cc0001")
    for scenario, score, danger in (
        ("refund_basic_01", 60, 0),
        ("refund_basic_01", 80, 0),
        ("brush_basic_01", 45, 1),
    ):
        session_id = db.create_session(user_id, scenario, "basic")
        db.add_message(session_id, "assistant", "开场白")
        db.add_message(session_id, "user", "我不转账")
        db.end_session(session_id)
        db.save_session_result(session_id, score, "中风险", bool(danger))
    return user_id


def test_summary_exposes_c_field_names(seeded):
    summary = analytics.get_user_summary(seeded)
    for key in ("session_count", "avg_score", "best_score", "danger_count"):
        assert key in summary
    assert summary["session_count"] == 3
    assert summary["danger_count"] == 1


def test_breakdown_exposes_scenario_name(seeded):
    breakdown = analytics.get_scenario_breakdown(seeded)
    assert isinstance(breakdown, pd.DataFrame)
    assert {"scenario_name", "avg_score", "session_count"} <= set(breakdown.columns)
    assert "refund_basic_01" in set(breakdown["scenario_name"])


def test_progress_exposes_c_columns(seeded):
    progress = analytics.get_progress(seeded, limit=5)
    assert {"id", "scenario_id", "started_at", "score", "dangerous_action", "risk_level"} <= set(
        progress.columns
    )
    # 趋势图要求按时间正序
    assert list(progress["id"]) == sorted(progress["id"])


def test_c_charts_accept_those_frames(seeded):
    progress = analytics.get_progress(seeded, limit=5)
    breakdown = analytics.get_scenario_breakdown(seeded)
    assert analytics.build_trend_chart(progress) is not None
    assert analytics.build_scenario_bar(breakdown) is not None
