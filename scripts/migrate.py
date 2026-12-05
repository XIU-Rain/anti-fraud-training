# -*- coding: utf-8 -*-
"""数据库迁移：新增 analyses 表。

要求：
- 幂等，可重复执行
- 演示前备份数据库
"""

import os
import sys
import shutil
from datetime import datetime

# 把项目根目录加入 Python 路径，解决找不到 core
PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from core.db import DB_PATH, get_conn

def backup_database():
    """演示 / 迁移前备份数据库文件。"""
    if not os.path.exists(DB_PATH):
        print(f"数据库不存在，跳过备份：{DB_PATH}")
        return

    backup_dir = os.path.join(
        os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
        "data",
        "backups",
    )
    os.makedirs(backup_dir, exist_ok=True)

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    backup_path = os.path.join(backup_dir, f"app_{timestamp}.db")

    shutil.copy2(DB_PATH, backup_path)
    print(f"数据库已备份：{backup_path}")


def table_exists(conn, table_name: str) -> bool:
    """判断表是否存在。"""
    row = conn.execute(
        """
        SELECT 1
        FROM sqlite_master
        WHERE type = 'table' AND name = ?
        """,
        (table_name,),
    ).fetchone()
    return row is not None


def migrate():
    print("开始执行迁移……")

    backup_database()

    conn = get_conn()

    with conn:
        # 如果已经存在就不再重复创建
        if not table_exists(conn, "analyses"):
            conn.execute(
                """
                CREATE TABLE analyses (
                    id                INTEGER PRIMARY KEY AUTOINCREMENT,
                    session_id        INTEGER NOT NULL REFERENCES sessions(id),
                    risk_score        REAL,
                    safety_score      REAL,
                    verify_score      REAL,
                    efficiency_score  REAL,
                    total_score       REAL,
                    created_at        TEXT NOT NULL
                )
                """
            )
            print("已创建 analyses 表")
        else:
            print("analyses 表已经存在，跳过创建")

        conn.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_analyses_session
            ON analyses(session_id)
            """
        )

    conn.close()
    print("迁移完成 ✅")


if __name__ == "__main__":
    migrate()
