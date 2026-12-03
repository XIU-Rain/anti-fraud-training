# -*- coding: utf-8 -*-
"""数据访问层：users / sessions / messages 三张表的连接与增删查。"""

import os
import sqlite3
from datetime import datetime

# 项目根目录下的 data/app.db
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB_PATH = os.path.join(BASE_DIR, "data", "app.db")


def _now():
    """返回当前时间的 ISO 格式字符串，统一用于所有时间字段。"""
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def get_conn():
    """获取数据库连接。

    统一在这里做三件事：开 WAL（应对 SQLite 写锁）、开外键约束、
    设置 busy_timeout 与短事务超时，并把行以字典方式返回。
    """
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    conn = sqlite3.connect(DB_PATH, timeout=5.0)
    conn.execute("PRAGMA journal_mode=WAL;")      # 读写并行，缓解 database is locked
    conn.execute("PRAGMA busy_timeout=5000;")     # 拿不到写锁时最多等 5 秒
    conn.execute("PRAGMA synchronous=NORMAL;")    # WAL 下的安全与性能折中
    conn.execute("PRAGMA foreign_keys=ON;")       # 启用外键
    conn.row_factory = sqlite3.Row                # 结果可按列名访问
    conn.text_factory = str                       # TEXT 按 str 返回，保证中文不乱码
    return conn


def init_db(rebuild=True):
    """初始化数据库：可选删除旧库，然后重建三张表。

    rebuild=True 时先删掉 app.db（及 WAL 附属文件），保证一键重建、结果可复现。
    """
    if rebuild:
        for suffix in ("", "-wal", "-shm"):
            path = DB_PATH + suffix
            if os.path.exists(path):
                os.remove(path)

    conn = get_conn()
    with conn:  # 短事务：with 块结束自动 commit
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS users (
                id         INTEGER PRIMARY KEY AUTOINCREMENT,
                nickname   TEXT NOT NULL,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS sessions (
                id                INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id           INTEGER NOT NULL REFERENCES users(id),
                scenario_id       TEXT,
                difficulty        TEXT,
                started_at        TEXT NOT NULL,
                ended_at          TEXT,
                score             REAL,
                risk_level        TEXT,
                dangerous_action INTEGER DEFAULT 0
            );

            CREATE TABLE IF NOT EXISTS messages (
                id          INTEGER PRIMARY KEY AUTOINCREMENT,
                session_id  INTEGER NOT NULL REFERENCES sessions(id),
                role        TEXT NOT NULL CHECK (role IN ('user','assistant','system')),
                content     TEXT NOT NULL,
                created_at  TEXT NOT NULL,
                latency_ms  INTEGER,
                risk_labels TEXT
            );
            CREATE TABLE IF NOT EXISTS analyses (
                id                INTEGER PRIMARY KEY AUTOINCREMENT,
                ssession_id        INTEGER NOT NULL REFERENCES sessions(id),
                risk_score        REAL,
                afety_score      REAL,
                verify_score      REAL,
                efficiency_score  REAL,
                total_score       REAL,
                created_at        TEXT NOT NULL
            );

            CREATE INDEX IF NOT EXISTS idx_analyses_session ON analyses(session_id);
            CREATE INDEX IF NOT EXISTS idx_sessions_user ON sessions(user_id);
            CREATE INDEX IF NOT EXISTS idx_messages_session ON messages(session_id);
            """
        )
    conn.close()


def create_session(user_id, scenario_id=None, difficulty=None):
    """新建一个训练会话，返回 session_id。"""
    conn = get_conn()
    with conn:
        cur = conn.execute(
            "INSERT INTO sessions (user_id, scenario_id, difficulty, started_at) "
            "VALUES (?, ?, ?, ?)",
            (user_id, scenario_id, difficulty, _now()),
        )
        session_id = cur.lastrowid
    conn.close()
    return session_id


def add_message(session_id, role, content, latency_ms=None, risk_labels=None):
    """写入一条消息，返回 message_id。

    latency_ms 为响应耗时埋点（D2 算 P95 用）；
    risk_labels 建议存 JSON 字符串，如 '["中奖","催促"]'。
    """
    conn = get_conn()
    with conn:
        cur = conn.execute(
            "INSERT INTO messages (session_id, role, content, created_at, latency_ms, risk_labels) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (session_id, role, content, _now(), latency_ms, risk_labels),
        )
        message_id = cur.lastrowid
    conn.close()
    return message_id


def get_session(session_id):
    """取一个会话及其全部消息。

    返回 dict：{"session": {...}, "messages": [{...}, ...]}；会话不存在返回 None。
    """
    conn = get_conn()
    row = conn.execute("SELECT * FROM sessions WHERE id = ?", (session_id,)).fetchone()
    if row is None:
        conn.close()
        return None
    msgs = conn.execute(
        "SELECT * FROM messages WHERE session_id = ? ORDER BY id", (session_id,)
    ).fetchall()
    result = {
        "session": dict(row),
        "messages": [dict(m) for m in msgs],
    }
    conn.close()
    return result


def list_sessions(user_id=None):
    """列出会话；传 user_id 则只列该用户的会话，按开始时间倒序。"""
    conn = get_conn()
    if user_id is None:
        rows = conn.execute("SELECT * FROM sessions ORDER BY id DESC").fetchall()
    else:
        rows = conn.execute(
            "SELECT * FROM sessions WHERE user_id = ? ORDER BY id DESC", (user_id,)
        ).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def add_user(nickname):
    """插入一个用户（昵称必须为虚构），返回 user_id。"""
    conn = get_conn()
    with conn:
        cur = conn.execute(
            "INSERT INTO users (nickname, created_at) VALUES (?, ?)",
            (nickname, _now()),
        )
        user_id = cur.lastrowid
    conn.close()
    return user_id

def get_recent_sessions(user_id, limit=5):
    """获取指定用户最近的会话，按开始时间倒序。"""
    conn = get_conn()
    rows = conn.execute(
        "SELECT * FROM sessions WHERE user_id = ? ORDER BY started_at DESC LIMIT ?",
        (user_id, limit)
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def get_session_messages(session_id):
    """获取指定会话的全部消息，按 id 升序。"""
    conn = get_conn()
    rows = conn.execute(
        "SELECT * FROM messages WHERE session_id = ? ORDER BY id",
        (session_id,)
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def count_sessions_by_scenario():
    """按场景统计会话数量。"""
    conn = get_conn()
    rows = conn.execute(
        "SELECT scenario_id, COUNT(*) AS session_count FROM sessions GROUP BY scenario_id"
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]

# ===================== analyses =====================

def save_analysis(
    session_id,
    risk_score,
    safety_score,
    verify_score,
    efficiency_score,
    total_score,
):
    """写入一条分析结果。"""
    conn = get_conn()
    try:
        cur = conn.execute(
            """
            INSERT INTO analyses (
                session_id,
                risk_score,
                safety_score,
                verify_score,
                efficiency_score,
                total_score,
                created_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                session_id,
                risk_score,
                safety_score,
                verify_score,
                efficiency_score,
                total_score,
                _now(),
            ),
        )
        conn.commit()
        return cur.lastrowid
    finally:
        conn.close()


def get_analysis_by_session(session_id):
    """查询某个会话最新一条分析记录。"""
    conn = get_conn()
    try:
        row = conn.execute(
            """
            SELECT *
            FROM analyses
            WHERE session_id = ?
            ORDER BY id DESC
            LIMIT 1
            """,
            (session_id,),
        ).fetchone()
        return dict(row) if row else None
    finally:
        conn.close()


def list_analyses(limit=20):
    """查询最近若干条分析记录。"""
    conn = get_conn()
    try:
        rows = conn.execute(
            """
            SELECT *
            FROM analyses
            ORDER BY id DESC
            LIMIT ?
            """,
            (limit,),
        ).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()
