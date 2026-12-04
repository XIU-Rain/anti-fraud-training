# -*- coding: utf-8 -*-
"""分析层：用临时 SQLite 库验证报告、历史、排行榜与图表。"""

import pandas as pd
import pytest

from core import analytics, db

RESULT = {
    "total": 72,
    "risk_recognition": 24,
    "safety_decision": 40,
    "efficiency": 16,
    "completion": 10,
    "dangerous_action": False,
    "refused_dangerous_action": True,
    "judge_results": [],
}


@pytest.fixture()
def temp_db(tmp_path, monkeypatch):
    path = tmp_path / "test.db"
    monkeypatch.setattr(db, "DB_PATH", str(path))
    db.init_db(rebuild=True)
    db.ensure_analysis_table()
    return path


def _seed(user_id, scenario_id, score, danger=0, minutes=5, result=RESULT):
    session_id = db.create_session(user_id, scenario_id, "basic")
    db.add_message(session_id, "assistant", "开场白")
    db.add_message(session_id, "user", "我不会转账")
    db.end_session(session_id)
    db.save_analysis_result(session_id, result)
    db.save_session_result(session_id, score, "中风险", bool(danger))
    return session_id


def test_empty_database_is_safe(temp_db):
    summary = analytics.get_user_summary(1)
    assert summary["session_count"] == 0
    assert summary["avg_score"] == 0
    assert analytics.get_scenario_breakdown(1).empty
    assert analytics.get_weakest_scenario(1) is None
    assert analytics.get_progress(1).empty
    assert analytics.get_latest_dims(1) is None
    assert analytics.get_leaderboard().empty
    assert analytics.build_trend_chart(pd.DataFrame()) is None
    assert analytics.build_radar_chart(None) is None


def test_summary_and_breakdown(temp_db):
    user_a = db.get_or_create_user("游客-aaaaaa")
    user_b = db.get_or_create_user("游客-bbbbbb")
    _seed(user_a, "refund_basic_01", 80)
    _seed(user_a, "refund_basic_01", 60, danger=1)
    _seed(user_b, "brush_basic_01", 90)

    summary = analytics.get_user_summary(user_a)
    assert summary["session_count"] == 2
    assert summary["avg_score"] == 70
    assert summary["best_score"] == 80
    assert summary["danger_count"] == 1

    breakdown = analytics.get_scenario_breakdown(user_a)
    assert list(breakdown["scenario_id"]) == ["refund_basic_01"]
    assert int(breakdown.iloc[0]["session_count"]) == 2

    weakest = analytics.get_weakest_scenario(user_a)
    assert weakest["scenario_id"] == "refund_basic_01"


def test_weakest_scenario_prefers_lowest_average(temp_db):
    user_id = db.get_or_create_user("游客-cccccc")
    _seed(user_id, "refund_basic_01", 85)
    _seed(user_id, "brush_basic_01", 45)
    _seed(user_id, "brush_basic_01", 55)

    weakest = analytics.get_weakest_scenario(user_id)
    assert weakest["scenario_id"] == "brush_basic_01"
    assert weakest["avg_score"] == 50


def test_progress_and_compare(temp_db):
    user_id = db.get_or_create_user("游客-dddddd")
    _seed(user_id, "refund_basic_01", 40)
    _seed(user_id, "refund_basic_01", 60)
    _seed(user_id, "refund_basic_01", 90)

    progress = analytics.get_progress(user_id, limit=2)
    assert list(progress["score"]) == [60, 90]

    pair = analytics.get_first_vs_latest(user_id)
    assert pair == {"first": 40.0, "latest": 90.0, "delta": 50.0}
    assert analytics.build_compare_chart(pair["first"], pair["latest"]) is not None


def test_latest_dims(temp_db):
    user_id = db.get_or_create_user("游客-eeeeee")
    _seed(user_id, "refund_basic_01", 72)
    dims = analytics.get_latest_dims(user_id)
    assert dims == {"risk_recognition": 24, "safety_decision": 40, "efficiency": 16, "completion": 10}
    assert analytics.build_radar_chart(dims) is not None


def test_legacy_analysis_without_new_dimensions_is_ignored(temp_db):
    user_id = db.get_or_create_user("游客-ffffff")
    legacy = {"total": 70, "risk_recognition": 30, "safety_decision": 30, "verification": 25, "communication": 15}
    _seed(user_id, "refund_basic_01", 70, result=legacy)
    assert analytics.get_latest_dims(user_id) is None


def test_leaderboard_is_anonymous_and_sorted(temp_db):
    user_a = db.get_or_create_user("游客-aaaaaa")
    user_b = db.get_or_create_user("游客-bbbbbb")
    legacy_user = db.get_or_create_user("训练用户")
    _seed(user_a, "refund_basic_01", 90)
    _seed(user_b, "refund_basic_01", 70)
    _seed(legacy_user, "refund_basic_01", 99)

    board = analytics.get_leaderboard()
    assert list(board["nickname"]) == ["游客-aaaaaa", "游客-bbbbbb"]
    assert board.iloc[0]["best_score"] == 90
    assert board.iloc[0]["fastest_sec"] is not None


def test_export_csv(temp_db):
    user_id = db.get_or_create_user("游客-gggggg")
    _seed(user_id, "refund_basic_01", 80)
    csv_text = analytics.export_sessions_csv(user_id)
    assert "局号" in csv_text
    assert "refund_basic_01" in csv_text
