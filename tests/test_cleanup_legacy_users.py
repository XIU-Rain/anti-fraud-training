"""旧昵称清理脚本的单元测试（用临时库，不动 data/app.db）。"""

from core import db
from scripts import cleanup_legacy_users as cleanup


def _prepare(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "DB_PATH", str(tmp_path / "cleanup.db"))
    db.init_db()
    conn = db.get_conn()
    legacy_id = db.get_or_create_user("训练用户")
    visitor_id = db.get_or_create_user("游客-abcdef")
    legacy_session = db.create_session(legacy_id, "refund_basic_01", "basic")
    visitor_session = db.create_session(visitor_id, "refund_basic_01", "basic")
    db.add_message(legacy_session, "user", "好的我转账")
    db.add_message(visitor_session, "user", "我不转账")
    db.save_analysis_result(visitor_session, {"total": 60})
    return conn, legacy_id, visitor_id, legacy_session, visitor_session


def test_find_legacy_users_excludes_visitors(tmp_path, monkeypatch):
    conn, legacy_id, visitor_id, legacy_session, _ = _prepare(tmp_path, monkeypatch)
    rows = cleanup.find_legacy_users(conn)
    assert rows == [(legacy_id, "训练用户", 1)]
    conn.close()


def test_delete_user_removes_related_rows_but_keeps_visitors(tmp_path, monkeypatch):
    conn, legacy_id, visitor_id, legacy_session, visitor_session = _prepare(
        tmp_path, monkeypatch
    )
    counts = cleanup.delete_user(conn, legacy_id)
    conn.commit()
    assert counts == {"analyses": 0, "messages": 1, "sessions": 1}

    assert conn.execute("SELECT COUNT(*) FROM users WHERE id = ?", (legacy_id,)).fetchone()[0] == 0
    assert conn.execute(
        "SELECT COUNT(*) FROM sessions WHERE id = ?", (legacy_session,)
    ).fetchone()[0] == 0
    # 访客的数据一条都不能少
    assert conn.execute("SELECT COUNT(*) FROM users WHERE id = ?", (visitor_id,)).fetchone()[0] == 1
    assert conn.execute(
        "SELECT COUNT(*) FROM sessions WHERE id = ?", (visitor_session,)
    ).fetchone()[0] == 1
    assert conn.execute("SELECT COUNT(*) FROM analyses").fetchone()[0] == 1
    conn.close()


def test_no_legacy_users_returns_empty(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "DB_PATH", str(tmp_path / "clean.db"))
    db.init_db()
    conn = db.get_conn()
    db.get_or_create_user("游客-123456")
    db.get_or_create_user("演示用户 B")
    assert cleanup.find_legacy_users(conn) == []
    conn.close()
