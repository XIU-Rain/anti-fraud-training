# -*- coding: utf-8 -*-
"""分析表 analyses 的读写、迁移与兼容入口。"""

import json
import sqlite3

import pytest

from core import db

RESULT = {
    "total": 72,
    "risk_recognition": 24,
    "safety_decision": 40,
    "efficiency": 16,
    "completion": 10,
    "dangerous_action": False,
}


@pytest.fixture()
def temp_db(tmp_path, monkeypatch):
    path = tmp_path / "test.db"
    monkeypatch.setattr(db, "DB_PATH", str(path))
    db.init_db(rebuild=True)
    return path


def _new_session():
    user_id = db.get_or_create_user("游客-test01")
    return db.create_session(user_id, "refund_basic_01", "basic")


def test_fresh_database_has_analyses_table(temp_db):
    conn = sqlite3.connect(temp_db)
    tables = {row[0] for row in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    conn.close()
    assert "analyses" in tables
    assert db.get_analysis(9999) is None


def test_pending_then_result(temp_db):
    session_id = _new_session()
    db.save_analysis_pending(session_id)
    assert db.get_analysis(session_id)["status"] == "pending"

    db.save_analysis_result(session_id, RESULT)
    analysis = db.get_analysis(session_id)
    assert analysis["status"] == "completed"
    assert analysis["result"]["total"] == 72
    assert analysis["scores"]["total_score"] == 72
    assert analysis["scores"]["safety_score"] == 40


def test_failure_keeps_reason(temp_db):
    session_id = _new_session()
    db.save_analysis_failed(session_id, "模型超时")
    analysis = db.get_analysis(session_id)
    assert analysis["status"] == "failed"
    assert "模型超时" in analysis["error_message"]
    assert analysis["result"] is None


def test_legacy_table_is_migrated_once(temp_db):
    session_id = _new_session()
    conn = sqlite3.connect(temp_db)
    with conn:
        conn.execute(
            """
            CREATE TABLE session_analyses (
                session_id INTEGER PRIMARY KEY,
                status TEXT NOT NULL,
                result_json TEXT,
                error_message TEXT,
                updated_at TEXT NOT NULL
            )
            """
        )
        conn.execute(
            "INSERT INTO session_analyses VALUES (?, 'completed', ?, NULL, '2026-12-01 10:00:00')",
            (session_id, json.dumps({**RESULT, "total": 66}, ensure_ascii=False)),
        )
    conn.close()

    db.ensure_analysis_table()
    analysis = db.get_analysis(session_id)
    assert analysis["status"] == "completed"
    assert analysis["result"]["total"] == 66

    # 再跑一次不会重复插入
    db.ensure_analysis_table()
    conn = sqlite3.connect(temp_db)
    count = conn.execute("SELECT COUNT(*) FROM analyses").fetchone()[0]
    conn.close()
    assert count == 1


def test_c_style_save_analysis_entry(temp_db):
    session_id = _new_session()
    db.save_analysis(
        session_id,
        risk_score=24,
        safety_score=40,
        efficiency_score=16,
        total_score=80,
        completion_score=10,
    )
    analysis = db.get_analysis(session_id)
    assert analysis["status"] == "completed"
    assert analysis["scores"]["risk_score"] == 24
    assert analysis["scores"]["total_score"] == 80


def test_list_unscored_analyses(temp_db):
    scored = _new_session()
    unscored = _new_session()
    db.save_analysis_result(scored, RESULT)
    db.save_session_result(scored, 72, "中风险", False)
    db.save_analysis_result(unscored, RESULT)

    pending = db.list_unscored_analyses()
    assert [row["session_id"] for row in pending] == [unscored]
