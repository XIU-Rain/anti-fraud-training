# -*- coding: utf-8 -*-
"""
scripts/backup_db.py

备份 / 恢复 SQLite 数据库（D5-C）。

用法：
    python scripts/backup_db.py                 # 备份到 backup/app_YYYYMMDD.db（覆盖当天旧备份）
    python scripts/backup_db.py --list          # 列出已有备份
    python scripts/backup_db.py --restore FILE  # 从备份恢复（会先自动备份当前库）
    python scripts/backup_db.py --no-prune      # 保留历史备份，不做保留策略

为什么用 sqlite3 的 backup API：直接 copy 一个开着 WAL 的 .db 可能拿到半截事务，
backup API 会拿一致性快照，WAL 里的内容也会一并落到备份文件里。

恢复命令（手动版）：
    cp data/app.db data/app.db.bak
    cp backup/app_YYYYMMDD.db data/app.db
    rm -f data/app.db-wal data/app.db-shm
"""

import argparse
import os
import sqlite3
import sys
from datetime import datetime

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from core.db import DB_PATH  # noqa: E402

BACKUP_DIR = os.path.join(PROJECT_ROOT, "backup")


def backup_path_for(now=None):
    now = now or datetime.now()
    return os.path.join(BACKUP_DIR, f"app_{now:%Y%m%d}.db")


def _normalize(path):
    """把备份文件切到 DELETE 日志模式并清掉附属文件，保证备份是单个自包含文件。"""
    for suffix in ("-wal", "-shm", "-journal"):
        side = path + suffix
        if os.path.exists(side):
            os.remove(side)
    conn = sqlite3.connect(path)
    try:
        conn.execute("PRAGMA journal_mode=DELETE")
    finally:
        conn.close()
    for suffix in ("-wal", "-shm", "-journal"):
        side = path + suffix
        if os.path.exists(side):
            os.remove(side)


def check_integrity(path):
    """返回 (ok, detail)；只用只读连接，不动源库。"""
    conn = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
    try:
        row = conn.execute("PRAGMA integrity_check").fetchone()
        return (row and row[0] == "ok"), (row[0] if row else "no result")
    finally:
        conn.close()


def count_rows(path):
    conn = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
    try:
        tables = [r[0] for r in conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"
        )]
        return {name: conn.execute(f'SELECT COUNT(*) FROM "{name}"').fetchone()[0] for name in tables}
    finally:
        conn.close()


def do_backup(target=None):
    if not os.path.exists(DB_PATH):
        raise SystemExit(f"源数据库不存在：{DB_PATH}")
    os.makedirs(BACKUP_DIR, exist_ok=True)
    target = target or backup_path_for()
    # 先写临时文件，成功后再替换，避免备份失败把当天旧备份弄坏
    tmp = target + ".tmp"
    if os.path.exists(tmp):
        os.remove(tmp)

    source = sqlite3.connect(DB_PATH)
    dest = sqlite3.connect(tmp)
    try:
        source.backup(dest)
    finally:
        dest.close()
        source.close()

    ok, detail = check_integrity(tmp)
    if not ok:
        os.remove(tmp)
        raise SystemExit(f"备份文件完整性检查失败：{detail}")
    _normalize(tmp)
    os.replace(tmp, target)

    src_size = os.path.getsize(DB_PATH)
    rows = count_rows(target)
    print(f"已备份：{DB_PATH} -> {target}")
    print(f"源库大小：{src_size / 1024:.1f} KB｜备份大小：{os.path.getsize(target) / 1024:.1f} KB")
    print("行数：" + "，".join(f"{k}={v}" for k, v in rows.items()))
    print("完整性：ok")
    return target


def do_restore(backup_file):
    if not os.path.exists(backup_file):
        raise SystemExit(f"备份文件不存在：{backup_file}")
    ok, detail = check_integrity(backup_file)
    if not ok:
        raise SystemExit(f"备份文件已损坏，拒绝恢复：{detail}")

    safety = do_backup(os.path.join(BACKUP_DIR, f"pre_restore_{datetime.now():%Y%m%d_%H%M%S}.db"))
    print(f"恢复前已自动备份当前库：{safety}")

    # 旧 WAL 里的内容不能留着，否则覆盖 app.db 后会被回放，导致恢复不干净
    for suffix in ("-wal", "-shm"):
        side = DB_PATH + suffix
        if os.path.exists(side):
            os.remove(side)

    source = sqlite3.connect(f"file:{backup_file}?mode=ro", uri=True)
    dest = sqlite3.connect(DB_PATH)
    try:
        source.backup(dest)
    finally:
        dest.close()
        source.close()

    ok, detail = check_integrity(DB_PATH)
    if not ok:
        raise SystemExit(f"恢复后完整性检查失败：{detail}")
    _normalize(DB_PATH)
    print(f"已恢复：{backup_file} -> {DB_PATH}")
    print("提示：如应用正在运行，请先停止再恢复，或恢复后重启应用。")


def do_list():
    if not os.path.isdir(BACKUP_DIR):
        print("还没有备份目录。")
        return
    files = sorted(f for f in os.listdir(BACKUP_DIR) if f.endswith(".db"))
    if not files:
        print("还没有备份文件。")
        return
    for name in files:
        path = os.path.join(BACKUP_DIR, name)
        ok, detail = check_integrity(path)
        print(f"{name}\t{os.path.getsize(path) / 1024:.1f} KB\t{'ok' if ok else '损坏: ' + detail}")


def main(argv=None):
    parser = argparse.ArgumentParser(description="备份 / 恢复防诈骗训练应用数据库")
    parser.add_argument("--list", action="store_true", help="列出已有备份")
    parser.add_argument("--restore", metavar="FILE", help="从备份恢复数据库")
    parser.add_argument("--target", help="自定义备份输出路径")
    args = parser.parse_args(argv)

    if args.list:
        do_list()
    elif args.restore:
        do_restore(args.restore)
    else:
        target = do_backup(args.target)
        print("\n恢复命令：")
        print(f"  cp {DB_PATH} {DB_PATH}.bak")
        print(f"  cp {target} {DB_PATH}")
        print(f'  rm -f "{DB_PATH}-wal" "{DB_PATH}-shm"')
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
