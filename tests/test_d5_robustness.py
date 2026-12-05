# -*- coding: utf-8 -*-
"""D5-C 边界与韧性测试：空输入、超长输入、重复消息、API 超时、数据库锁定、备份恢复。

这些用例对应 D5 任务书里「现场可能崩」的场景，P0 修复后应全部通过。
"""

import json
import os
import sqlite3
import sys
import threading
import time
from pathlib import Path

import pytest

from core import db
from core.analysis import analyze_conversation

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import backup_db  # noqa: E402


@pytest.fixture()
def temp_db(tmp_path, monkeypatch):
    path = tmp_path / "test.db"
    monkeypatch.setattr(db, "DB_PATH", str(path))
    db.init_db(rebuild=True)
    return path


def _new_session():
    user_id = db.get_or_create_user("游客-d5")
    return db.create_session(user_id, "phone_police", "hard")


# ---------------------------------------------------------------- P0 白屏
def test_fresh_init_db_does_not_crash_and_builds_indexes(temp_db):
    """P0 回归：全新库 init_db 不能因为 analyses 建表语句崩掉。"""
    conn = sqlite3.connect(temp_db)
    indexes = {row[0] for row in conn.execute(
        "SELECT name FROM sqlite_master WHERE type='index'"
    )}
    tables = {row[0] for row in conn.execute(
        "SELECT name FROM sqlite_master WHERE type='table'"
    )}
    conn.close()
    assert {"idx_sessions_user", "idx_messages_session", "idx_analyses_session"} <= indexes
    assert {"users", "sessions", "messages", "analyses"} <= tables


# ---------------------------------------------------------------- 空输入
def test_empty_conversation_raises_readable_error():
    with pytest.raises(ValueError) as excinfo:
        analyze_conversation([])
    assert "没有可分析的消息" in str(excinfo.value)

    with pytest.raises(ValueError):
        analyze_conversation([
            {"id": "m1", "role": "user", "text": "   "},
        ])


def test_analysis_failure_keeps_real_reason(temp_db):
    """P0 回归：复盘失败要能看到真实原因，而不是一句套话。"""
    session_id = _new_session()
    db.end_session(session_id)

    try:
        analyze_conversation([])
    except ValueError as exc:
        db.save_analysis_failed(session_id, f"复盘生成失败：{exc}")

    analysis = db.get_analysis(session_id)
    assert analysis["status"] == "failed"
    assert "没有可分析的消息" in analysis["error_message"]
    assert len(analysis["error_message"]) <= 500


def test_retry_after_failure_overwrites_to_completed(temp_db):
    session_id = _new_session()
    db.save_analysis_pending(session_id)
    db.save_analysis_failed(session_id, "复盘生成失败：timeout")
    db.save_analysis_pending(session_id)
    db.save_analysis_result(session_id, {"total": 66, "judge_results": []})

    analysis = db.get_analysis(session_id)
    assert analysis["status"] == "completed"
    assert analysis["error_message"] is None
    assert analysis["result"]["total"] == 66


# ---------------------------------------------------------------- 超长输入
def test_5000_char_message_roundtrip(temp_db):
    session_id = _new_session()
    text = "这是一段很长的输入。" * 500  # 5000 字
    text = text[:5000]
    assert len(text) == 5000

    message_id = db.add_message(session_id, "user", text)
    assert message_id > 0

    data = db.get_session(session_id)
    assert data["messages"][0]["content"] == text
    assert len(data["messages"][0]["content"]) == 5000


def test_duplicate_content_messages_have_distinct_ids(temp_db):
    """相同内容允许重复写入（去重由界面层负责），但主键必须各自独立。"""
    session_id = _new_session()
    first = db.add_message(session_id, "user", "重复点击测试")
    second = db.add_message(session_id, "user", "重复点击测试")
    assert first != second
    assert len(db.get_session(session_id)["messages"]) == 2


# ---------------------------------------------------------------- 数据库锁定
def test_wal_and_busy_timeout_enabled(temp_db):
    conn = db.get_conn()
    try:
        mode = conn.execute("PRAGMA journal_mode").fetchone()[0].lower()
        timeout = conn.execute("PRAGMA busy_timeout").fetchone()[0]
    finally:
        conn.close()
    assert mode == "wal"
    assert timeout == 5000


def test_write_waits_for_lock_then_succeeds(temp_db):
    """写锁被占用时，busy_timeout 内的写入会排队等待而不是立刻报 database is locked。"""
    session_id = _new_session()
    holder = sqlite3.connect(str(temp_db), timeout=5.0)
    holder.execute("BEGIN IMMEDIATE")  # 占住写锁

    errors = []

    def writer():
        try:
            db.add_message(session_id, "user", "锁等待测试")
        except Exception as exc:  # pragma: no cover - 失败时便于定位
            errors.append(exc)

    thread = threading.Thread(target=writer)
    thread.start()
    time.sleep(0.3)
    holder.commit()  # 释放写锁，写线程应随即成功
    holder.close()
    thread.join(timeout=10)

    assert not errors, errors
    assert len(db.get_session(session_id)["messages"]) == 1


def test_concurrent_writes_do_not_raise_locked(temp_db):
    session_id = _new_session()
    errors = []

    def writer(tag):
        try:
            for i in range(25):
                db.add_message(session_id, "user", f"并发写入-{tag}-{i}")
        except Exception as exc:
            errors.append(exc)

    threads = [threading.Thread(target=writer, args=(tag,)) for tag in range(4)]
    for t in threads:
        t.start()
    for t in threads:
        t.join(timeout=30)

    assert not errors, errors
    assert len(db.get_session(session_id)["messages"]) == 100


# ---------------------------------------------------------------- 备份/恢复
def test_backup_then_restore_roundtrip(temp_db, tmp_path, monkeypatch):
    session_id = _new_session()
    for i in range(5):
        db.add_message(session_id, "user", f"备份前的消息 {i}")

    backup_dir = tmp_path / "backup"
    monkeypatch.setattr(backup_db, "BACKUP_DIR", str(backup_dir))
    monkeypatch.setattr(backup_db, "DB_PATH", str(temp_db))

    target = backup_db.do_backup()
    assert os.path.exists(target)
    assert os.path.basename(target).startswith("app_") and target.endswith(".db")
    ok, _ = backup_db.check_integrity(target)
    assert ok

    # 模拟事故：删光数据
    conn = sqlite3.connect(str(temp_db))
    with conn:
        conn.execute("DELETE FROM messages")
    conn.close()
    assert db.get_session(session_id)["messages"] == []

    backup_db.do_restore(target)
    assert len(db.get_session(session_id)["messages"]) == 5

    # 恢复前的自动备份也要落下
    safety = [f for f in os.listdir(backup_dir) if f.startswith("pre_restore_")]
    assert safety


def test_backup_uses_single_file_naming(temp_db, monkeypatch):
    monkeypatch.setattr(backup_db, "DB_PATH", str(temp_db))
    path = backup_db.backup_path_for()
    assert os.path.basename(path).startswith("app_")
    assert len(os.path.splitext(os.path.basename(path))[0]) == len("app_YYYYMMDD")
