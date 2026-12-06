# -*- coding: utf-8 -*-
"""D7-C 导出演示数据 CSV（sessions / messages 两张表 + 指标摘要）。

只读导出，不改数据库；导出内容用于交付与外部核对，不含任何真实个人信息
（演示库本身只有固定演示对话，导出前仍会跑一遍脱敏）。

用法：
    python scripts/d7_export_csv.py                 # 导出到 data/exports/
    python scripts/d7_export_csv.py --outdir docs/demo_data
"""

from __future__ import annotations

import argparse
import csv
import os
import sys
from datetime import datetime

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BASE_DIR)

from core.db import DB_PATH, get_conn  # noqa: E402
from core.privacy import scrub  # noqa: E402

SESSION_FIELDS = [
    "session_id", "user_id", "nickname", "scenario_id", "difficulty",
    "started_at", "ended_at", "minutes", "score", "risk_level",
    "dangerous_action", "analysis_status",
]

MESSAGE_FIELDS = ["session_id", "seq", "role", "content"]


def collect():
    conn = get_conn()
    try:
        sessions = conn.execute(
            """
            SELECT s.id, s.user_id, u.nickname, s.scenario_id, s.difficulty,
                   s.started_at, s.ended_at, s.score, s.risk_level,
                   s.dangerous_action,
                   (SELECT status FROM analyses a WHERE a.session_id = s.id) AS analysis_status,
                   CASE WHEN s.ended_at IS NOT NULL
                        THEN ROUND((julianday(s.ended_at) - julianday(s.started_at)) * 1440, 1)
                        ELSE NULL END AS minutes
            FROM sessions s LEFT JOIN users u ON u.id = s.user_id
            ORDER BY s.id
            """
        ).fetchall()
        messages = conn.execute(
            "SELECT session_id, id, role, content FROM messages ORDER BY session_id, id"
        ).fetchall()
    finally:
        conn.close()
    return sessions, messages


def write_csv(path, fields, rows):
    with open(path, "w", encoding="utf-8-sig", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def main():
    parser = argparse.ArgumentParser(description="导出演示数据 CSV")
    parser.add_argument("--outdir", default=os.path.join(BASE_DIR, "data", "exports"))
    args = parser.parse_args()

    if not os.path.exists(DB_PATH):
        raise SystemExit(f"数据库不存在：{DB_PATH}，先跑 scripts/reset_demo.py --yes --rebuild")

    sessions, messages = collect()
    if not sessions:
        raise SystemExit("库里没有训练记录，先跑 scripts/reset_demo.py --yes --rebuild")

    os.makedirs(args.outdir, exist_ok=True)
    session_rows = []
    for row in sessions:
        record = {
            "session_id": row["id"],
            "user_id": row["user_id"],
            "nickname": row["nickname"],
            "scenario_id": row["scenario_id"],
            "difficulty": row["difficulty"],
            "started_at": row["started_at"],
            "ended_at": row["ended_at"],
            "minutes": row["minutes"],
            "score": row["score"],
            "risk_level": row["risk_level"],
            "dangerous_action": row["dangerous_action"],
            "analysis_status": row["analysis_status"],
        }
        session_rows.append({k: scrub(v) if isinstance(v, str) else v for k, v in record.items()})
    message_rows = []
    seq = {}
    for row in messages:
        seq[row["session_id"]] = seq.get(row["session_id"], 0) + 1
        message_rows.append({
            "session_id": row["session_id"],
            "seq": seq[row["session_id"]],
            "role": row["role"],
            "content": scrub(row["content"]),
        })

    sessions_path = os.path.join(args.outdir, "demo_sessions.csv")
    messages_path = os.path.join(args.outdir, "demo_messages.csv")
    write_csv(sessions_path, SESSION_FIELDS, session_rows)
    write_csv(messages_path, MESSAGE_FIELDS, message_rows)

    finished = [row for row in session_rows if row["ended_at"]]
    scored = [float(row["score"]) for row in session_rows if row["score"] is not None]
    avg_minutes = [float(row["minutes"]) for row in finished if row["minutes"] is not None]
    print(f"导出会话 {len(session_rows)} 条 → {sessions_path}")
    print(f"导出消息 {len(message_rows)} 条 → {messages_path}")
    print(
        f"完成 {len(finished)}/{len(session_rows)} 局，"
        f"平均分 {round(sum(scored) / len(scored), 1) if scored else '-'}，"
        f"平均用时 {round(sum(avg_minutes) / len(avg_minutes), 1) if avg_minutes else '-'} 分钟"
    )
    print(f"生成时间：{datetime.now():%Y-%m-%d %H:%M}")


if __name__ == "__main__":
    main()
