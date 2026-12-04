# -*- coding: utf-8 -*-
"""演示环境一键重置脚本。

用途：
- 清空 demo 用户的 messages / sessions
- 保留场景配置（data/scenarios.json）
- 可选：重建数据库

用法：
    python scripts/reset_demo.py
    python scripts/reset_demo.py --yes
    python scripts/reset_demo.py --rebuild
"""

import argparse
import sys
import os

# 让脚本在项目根目录运行时也能导入 core
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BASE_DIR)

from core.db import get_conn, init_db, DB_PATH

DEMO_NICKNAME = "demo"


def find_demo_user_id():
    """查找 demo 用户。"""
    conn = get_conn()
    row = conn.execute(
        "SELECT id, nickname FROM users WHERE nickname = ?",
        (DEMO_NICKNAME,)
    ).fetchone()
    conn.close()

    if row is None:
        return None
    return dict(row)


def reset_demo_data():
    """删除 demo 用户对应的消息与会话。"""
    user = find_demo_user_id()

    if user is None:
        print(f"[INFO] 未找到用户：{DEMO_NICKNAME}，无需清理。")
        return

    user_id = user["id"]
    conn = get_conn()

    with conn:
        # 先删消息，再删会话，最后删用户
        conn.execute(
            "DELETE FROM messages WHERE session_id IN (SELECT id FROM sessions WHERE user_id = ?)",
            (user_id,)
        )
        deleted_sessions = conn.execute(
            "DELETE FROM sessions WHERE user_id = ?",
            (user_id,)
        )
        deleted_user = conn.execute(
            "DELETE FROM users WHERE id = ?",
            (user_id,)
        )

    conn.close()

    print(f"[INFO] 已清理 demo 用户 (id={user_id})")
    print(f"[INFO] 删除会话：{deleted_sessions.rowcount}")
    print(f"[INFO] 删除用户：{deleted_user.rowcount}")


def main():
    parser = argparse.ArgumentParser(description="重置演示数据")
    parser.add_argument(
        "--yes", "-y",
        action="store_true",
        help="跳过确认提示"
    )
    parser.add_argument(
        "--rebuild",
        action="store_true",
        help="重建数据库（会删除 app.db）"
    )
    args = parser.parse_args()

    print("=" * 50)
    print("演示环境重置")
    print(f"数据库：{DB_PATH}")
    print("注意：保留场景配置，仅清理 demo 用户数据")
    print("=" * 50)

    if not args.yes:
        confirm = input("确认继续？输入 y / yes：").strip().lower()
        if confirm not in ("y", "yes"):
            print("[CANCEL] 用户取消。")
            return

    try:
        if args.rebuild:
            print("[INFO] 正在重建数据库...")
            init_db(rebuild=True)
            print("[INFO] 数据库已重建。")
        else:
            reset_demo_data()

        print("[DONE] 重置完成。")
    except Exception as e:
        print(f"[ERROR] 重置失败：{e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
