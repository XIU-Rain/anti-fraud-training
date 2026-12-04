"""清理旧昵称账号（只删「训练用户」这类历史数据，不动访客与演示数据）。

用法：
    python -m scripts.cleanup_legacy_users            # 只预览，不删除
    python -m scripts.cleanup_legacy_users --yes      # 真正删除

保留规则：昵称以「游客-」「演示用户」「匿名」开头的账号都保留；
其余（例如早期手工测试用的「训练用户」「测试用户」）连同其
sessions / messages / analyses 一起删除。
"""

import argparse
import sqlite3
from pathlib import Path

from core import db

KEEP_PREFIXES = ("游客-", "演示用户", "匿名")


def find_legacy_users(conn):
    """找出需要清理的账号，返回 [(id, nickname, session_count)]。"""
    placeholders = " OR ".join("nickname LIKE ?" for _ in KEEP_PREFIXES)
    keep_params = [f"{prefix}%" for prefix in KEEP_PREFIXES]
    rows = conn.execute(
        f"""
        SELECT u.id, u.nickname, COUNT(s.id) AS session_count
        FROM users AS u
        LEFT JOIN sessions AS s ON s.user_id = u.id
        WHERE NOT ({placeholders})
        GROUP BY u.id
        ORDER BY u.id
        """,
        keep_params,
    ).fetchall()
    return [(row["id"], row["nickname"], row["session_count"]) for row in rows]


def delete_user(conn, user_id):
    """删掉一个账号及其全部训练数据，返回删除的条数。"""
    session_ids = [
        row["id"]
        for row in conn.execute("SELECT id FROM sessions WHERE user_id = ?", (user_id,))
    ]
    counts = {"analyses": 0, "messages": 0, "sessions": 0}
    for session_id in session_ids:
        counts["analyses"] += conn.execute(
            "DELETE FROM analyses WHERE session_id = ?", (session_id,)
        ).rowcount
        counts["messages"] += conn.execute(
            "DELETE FROM messages WHERE session_id = ?", (session_id,)
        ).rowcount
    if session_ids:
        placeholders = ",".join("?" for _ in session_ids)
        counts["sessions"] = conn.execute(
            f"DELETE FROM sessions WHERE id IN ({placeholders})", session_ids
        ).rowcount
    conn.execute("DELETE FROM users WHERE id = ?", (user_id,))
    return counts


def main():
    parser = argparse.ArgumentParser(description="清理旧昵称账号")
    parser.add_argument("--yes", action="store_true", help="确认删除（默认只预览）")
    args = parser.parse_args()

    if not Path(db.DB_PATH).exists():
        print(f"数据库不存在：{db.DB_PATH}")
        return

    conn = db.get_conn()
    try:
        legacy = find_legacy_users(conn)
        if not legacy:
            print("没有需要清理的旧账号。")
            return
        print(f"数据库：{db.DB_PATH}")
        print(f"待清理 {len(legacy)} 个账号（保留前缀：{'、'.join(KEEP_PREFIXES)}）：")
        for user_id, nickname, session_count in legacy:
            print(f"  - #{user_id} {nickname}（{session_count} 局训练）")
        if not args.yes:
            print("\n预览模式，未删除；确认无误后加 --yes 执行。")
            return
        total = {"analyses": 0, "messages": 0, "sessions": 0, "users": 0}
        for user_id, nickname, _ in legacy:
            counts = delete_user(conn, user_id)
            for key in ("analyses", "messages", "sessions"):
                total[key] += counts[key]
            total["users"] += 1
        conn.commit()
        print(
            "已删除："
            f"{total['users']} 个账号、{total['sessions']} 局训练、"
            f"{total['messages']} 条消息、{total['analyses']} 份复盘。"
        )
    except sqlite3.Error as exc:
        conn.rollback()
        print(f"清理失败，已回滚：{exc}")
        raise SystemExit(1)
    finally:
        conn.close()


if __name__ == "__main__":
    main()
