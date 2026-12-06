# -*- coding: utf-8 -*-
"""D7-C 清理数据库：删除测试用户/对话，只保留演示账号与固定 2 条 demo。

做三件事（默认只预览，--yes 才写）：
1. 统计当前用户/会话/消息/复盘数量；
2. 删除演示账号以外的所有账号及其会话、消息、复盘（测试账号、临时访客）；
3. 演示账号若超过 N 条（默认 2），只保留最新 N 条；最后 VACUUM 压缩文件。

演示账号：?u=d3a000000001 → 昵称「游客-d3a000」（与 scripts/reset_demo.py 一致）。
如果演示账号不存在或记录不足 2 条，请先跑：
    python scripts/reset_demo.py --yes --rebuild

用法：
    python scripts/d7_clean_db.py            # 预览
    python scripts/d7_clean_db.py --yes      # 执行
"""

from __future__ import annotations

import argparse
import os
import sys

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BASE_DIR)

from core.db import DB_PATH, get_conn  # noqa: E402

DEMO_NICKNAME = "游客-d3a000"


def counts(conn):
    return {
        "users": conn.execute("SELECT COUNT(*) FROM users").fetchone()[0],
        "sessions": conn.execute("SELECT COUNT(*) FROM sessions").fetchone()[0],
        "messages": conn.execute("SELECT COUNT(*) FROM messages").fetchone()[0],
        "analyses": conn.execute("SELECT COUNT(*) FROM analyses").fetchone()[0],
    }


def delete_user_data(conn, user_id):
    conn.execute(
        "DELETE FROM analyses WHERE session_id IN (SELECT id FROM sessions WHERE user_id = ?)",
        (user_id,),
    )
    conn.execute(
        "DELETE FROM messages WHERE session_id IN (SELECT id FROM sessions WHERE user_id = ?)",
        (user_id,),
    )
    conn.execute("DELETE FROM sessions WHERE user_id = ?", (user_id,))
    conn.execute("DELETE FROM users WHERE id = ?", (user_id,))


def main():
    parser = argparse.ArgumentParser(description="清理测试用户/对话，只留演示账号与 2 条 demo")
    parser.add_argument("--yes", action="store_true", help="真正写入（默认只预览）")
    parser.add_argument("--keep", type=int, default=2, help="演示账号保留几条训练记录（默认 2）")
    parser.add_argument("--keep-nickname", default=DEMO_NICKNAME)
    args = parser.parse_args()

    if not os.path.exists(DB_PATH):
        raise SystemExit(f"数据库不存在：{DB_PATH}")

    conn = get_conn()
    try:
        before = counts(conn)
        demo = conn.execute(
            "SELECT id FROM users WHERE nickname = ?", (args.keep_nickname,)
        ).fetchone()
        others = conn.execute(
            "SELECT id, nickname FROM users WHERE nickname != ?", (args.keep_nickname,)
        ).fetchall()
        print(f"清理前：{before}")
        print(f"演示账号：{args.keep_nickname!r} → {'存在 id=%s' % demo['id'] if demo else '不存在'}")
        print(f"待删除账号 {len(others)} 个：" + ", ".join(f"{r['nickname']}(id={r['id']})" for r in others[:12]))

        if demo is None:
            print("⚠ 演示账号不存在，请先执行：python scripts/reset_demo.py --yes --rebuild")
            return 1 if not args.yes else 1

        demo_sessions = conn.execute(
            "SELECT id FROM sessions WHERE user_id = ? ORDER BY id DESC", (demo["id"],)
        ).fetchall()
        extra = demo_sessions[args.keep:]
        print(f"演示账号记录 {len(demo_sessions)} 条，保留最新 {args.keep} 条，多余 {len(extra)} 条")
        if not args.yes:
            print("\n预览模式：加 --yes 才会真正删除。")
            return 0

        if demo_sessions:
            # 只保留最新 N 条（先删多余会话的数据）
            for row in extra:
                sid = row["id"]
                conn.execute("DELETE FROM analyses WHERE session_id = ?", (sid,))
                conn.execute("DELETE FROM messages WHERE session_id = ?", (sid,))
                conn.execute("DELETE FROM sessions WHERE id = ?", (sid,))
        for row in others:
            delete_user_data(conn, row["id"])
        conn.commit()

        after = counts(conn)
        print(f"清理后：{after}")
        conn.execute("VACUUM")
        print(f"数据库大小：{os.path.getsize(DB_PATH) / 1024:.1f} KB")
        left = conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]
        if left != 1:
            print(f"⚠ 仍有 {left} 个账号，请检查")
            return 1
        return 0
    finally:
        conn.close()


if __name__ == "__main__":
    raise SystemExit(main())
