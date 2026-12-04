# -*- coding: utf-8 -*-
"""数据访问层：users / sessions / messages 三张表的连接与增删查。"""

import json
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
    # 分析表与业务表一起就绪，避免新库缺表
    ensure_analysis_table()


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





def get_or_create_user(nickname):
    """按昵称查找用户；不存在时才创建。"""
    conn = get_conn()

    row = conn.execute(
        "SELECT id FROM users WHERE nickname = ? ORDER BY id DESC LIMIT 1",
        (nickname,)
    ).fetchone()

    if row is not None:
        user_id = row["id"]
    else:
        with conn:
            cur = conn.execute(
                "INSERT INTO users (nickname, created_at) VALUES (?, ?)",
                (nickname, _now())
            )
            user_id = cur.lastrowid

    conn.close()
    return user_id


def end_session(session_id):
    """结束训练会话，记录结束时间。"""
    conn = get_conn()
    with conn:
        conn.execute(
            "UPDATE sessions SET ended_at = ? WHERE id = ?",
            (_now(), session_id)
        )
    conn.close()


def ensure_analysis_table():
    """建分析表 analyses（C 线 schema，修正列名；幂等，可重复调用）。

    历史库里的 session_analyses 会被就地迁移一次，旧表保留只读，
    避免 D3 时期的数据丢失。
    """
    conn = get_conn()
    try:
        with conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS analyses (
                    id               INTEGER PRIMARY KEY AUTOINCREMENT,
                    session_id       INTEGER NOT NULL REFERENCES sessions(id),
                    status           TEXT NOT NULL DEFAULT 'pending'
                        CHECK (status IN ('pending', 'completed', 'failed')),
                    risk_score       REAL,
                    safety_score     REAL,
                    efficiency_score REAL,
                    completion_score REAL,
                    total_score      REAL,
                    result_json      TEXT,
                    error_message    TEXT,
                    created_at       TEXT NOT NULL,
                    updated_at       TEXT NOT NULL
                )
                """
            )
            conn.execute(
                "CREATE UNIQUE INDEX IF NOT EXISTS idx_analyses_session ON analyses(session_id)"
            )
        _migrate_session_analyses(conn)

    finally:
        conn.close()



def _migrate_session_analyses(conn):
    """把旧表 session_analyses 的记录搬进 analyses（幂等）。"""
    exists = conn.execute(
        "SELECT 1 FROM sqlite_master WHERE type='table' AND name='session_analyses'"
    ).fetchone()
    if not exists:
        return
    rows = conn.execute(
        """
        SELECT session_id, status, result_json, error_message, updated_at
        FROM session_analyses
        """
    ).fetchall()
    for row in rows:
        if conn.execute(
            "SELECT 1 FROM analyses WHERE session_id = ?", (row["session_id"],)
        ).fetchone():
            continue
        result = None
        if row["result_json"]:
            try:
                result = json.loads(row["result_json"])
            except ValueError:
                result = None
        with conn:
            conn.execute(
                """
                INSERT INTO analyses
                    (session_id, status, risk_score, safety_score,
                     efficiency_score, completion_score, total_score,
                     result_json, error_message, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    row["session_id"],
                    row["status"],
                    (result or {}).get("risk_recognition"),
                    (result or {}).get("safety_decision"),
                    (result or {}).get("efficiency"),
                    (result or {}).get("completion"),
                    (result or {}).get("total"),
                    row["result_json"],
                    row["error_message"],
                    row["updated_at"],
                    row["updated_at"],
                ),
            )


def save_analysis_pending(session_id):
    """把一局标记为 pending，表示复盘正在进行。"""
    _upsert_analysis(session_id, status="pending", result=None, error_message=None)


def save_analysis_result(session_id, result):
    """保存复盘结果，状态记为 completed（覆盖旧结果）。"""
    if not isinstance(result, dict):
        raise TypeError("result 必须是 dict")
    _upsert_analysis(session_id, status="completed", result=result, error_message=None)


def save_analysis_failed(session_id, error_message):
    """记录复盘失败原因，状态记为 failed。"""
    if not isinstance(error_message, str):
        error_message = str(error_message)
    _upsert_analysis(session_id, status="failed", result=None, error_message=error_message[:500])


def _upsert_analysis(session_id, status, result, error_message):
    """统一写 analyses：同一局只保留一行。"""
    now = _now()
    result_json = json.dumps(result, ensure_ascii=False) if result is not None else None
    payload = (
        (result or {}).get("risk_recognition"),
        (result or {}).get("safety_decision"),
        (result or {}).get("efficiency"),
        (result or {}).get("completion"),
        (result or {}).get("total"),
    )
    conn = get_conn()
    try:
        with conn:
            conn.execute(
                """
                INSERT INTO analyses
                    (session_id, status, risk_score, safety_score,
                     efficiency_score, completion_score, total_score,
                     result_json, error_message, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(session_id) DO UPDATE SET
                    status = excluded.status,
                    risk_score = excluded.risk_score,
                    safety_score = excluded.safety_score,
                    efficiency_score = excluded.efficiency_score,
                    completion_score = excluded.completion_score,
                    total_score = excluded.total_score,
                    result_json = excluded.result_json,
                    error_message = excluded.error_message,
                    updated_at = excluded.updated_at
                """,
                (session_id, status, *payload, result_json, error_message, now, now),
            )
    finally:
        conn.close()


def save_analysis(session_id, risk_score=None, safety_score=None, verify_score=None,
                  efficiency_score=None, total_score=None, completion_score=None):
    """C 线兼容入口：按分项写一行分析记录。

    verify_score 是旧口径的「核实意识」，新口径用效率/完成度表达，
    这里保留参数但不入库，避免跨线调用直接报错。
    """
    conn = get_conn()
    try:
        with conn:
            conn.execute(
                """
                INSERT INTO analyses
                    (session_id, status, risk_score, safety_score,
                     efficiency_score, completion_score, total_score,
                     result_json, error_message, created_at, updated_at)
                VALUES (?, 'completed', ?, ?, ?, ?, ?, NULL, NULL, ?, ?)
                ON CONFLICT(session_id) DO UPDATE SET
                    status = 'completed',
                    risk_score = excluded.risk_score,
                    safety_score = excluded.safety_score,
                    efficiency_score = excluded.efficiency_score,
                    completion_score = excluded.completion_score,
                    total_score = excluded.total_score,
                    updated_at = excluded.updated_at
                """,
                (session_id, risk_score, safety_score, efficiency_score,
                 completion_score, total_score, _now(), _now()),
            )
    finally:
        conn.close()


def get_analysis(session_id):
    """取某局的复盘记录；没有记录返回 None。"""
    conn = get_conn()
    try:
        row = conn.execute(
            """
 

            SELECT session_id, status, risk_score, safety_score, efficiency_score,
                   completion_score, total_score, result_json, error_message, updated_at
            FROM analyses
            WHERE session_id = ?
            """,
            (session_id,),
        ).fetchone()
        if row is not None:
            result = json.loads(row["result_json"]) if row["result_json"] else None
            return {
                "session_id": row["session_id"],
                "status": row["status"],
                "result": result,
                "scores": {
                    "risk_score": row["risk_score"],
                    "safety_score": row["safety_score"],
                    "efficiency_score": row["efficiency_score"],
                    "completion_score": row["completion_score"],
                    "total_score": row["total_score"],
                },
                "error_message": row["error_message"],
                "updated_at": row["updated_at"],
            }
        # 老库还没迁移时，回落旧表；旧表不存在就当作没有记录
        try:
            legacy = conn.execute(
                "SELECT session_id, status, result_json, error_message, updated_at "
                "FROM session_analyses WHERE session_id = ?",
                (session_id,),
            ).fetchone()
        except sqlite3.OperationalError:
            legacy = None
        if legacy is None:
            return None
        result = json.loads(legacy["result_json"]) if legacy["result_json"] else None
        return {
            "session_id": legacy["session_id"],
            "status": legacy["status"],
            "result": result,
            "scores": {},
            "error_message": legacy["error_message"],
            "updated_at": legacy["updated_at"],
        }

    finally:
        conn.close()




def list_analyses(limit=50):
    """最近的分析记录（管理/调试用）。"""
    conn = get_conn()
    rows = conn.execute(
        "SELECT * FROM analyses ORDER BY id DESC LIMIT ?", (limit,)
    ).fetchall()
    conn.close()
    return [dict(row) for row in rows]


get_analysis_by_session = get_analysis


def save_session_result(session_id, total, risk_level, dangerous_action):
    """把复盘总分回写到 sessions，历史页/报告/排行榜都读这一份。"""
    conn = get_conn()
    with conn:
        conn.execute(
            "UPDATE sessions SET score = ?, risk_level = ?, dangerous_action = ? WHERE id = ?",
            (float(total), risk_level, 1 if dangerous_action else 0, session_id),
        )
    conn.close()


def list_unscored_analyses():
    """已完成复盘、但 sessions 还没回写分数的记录（用于历史数据补齐）。"""
    conn = get_conn()
    rows = conn.execute(
        """
        SELECT s.id AS session_id, a.result_json AS result_json
        FROM sessions s
        JOIN analyses a ON a.session_id = s.id
        WHERE a.status = 'completed' AND s.score IS NULL AND a.result_json IS NOT NULL
        ORDER BY s.id
        """
    ).fetchall()
    conn.close()
    return [dict(row) for row in rows]

