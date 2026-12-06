# -*- coding: utf-8 -*-
"""D7-C 隐私扫描：数据库与仓库文本里有没有真实个人信息 / 泄露的 Key。

检查对象：
1. 数据库：users.nickname、messages.content、analyses.result_json/error_message
2. 仓库文本：README/docs/data/*.json/*.md 等（跳过 .git/.venv/__pycache__）
3. 日志：仓库内 *.log、logs/ 目录

判定：完整手机号（1[3-9] 后 9 位）、身份证号、邮箱、sk- 长串、银行卡号。
命中即打印位置与脱敏后的片段，并以退出码 1 结束（便于 CI/验收）。

用法：
    python scripts/d7_pii_scan.py
    python scripts/d7_pii_scan.py --db-only
"""

from __future__ import annotations

import argparse
import os
import re
import sys

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BASE_DIR)

from core.db import DB_PATH, get_conn  # noqa: E402
from core.privacy import scrub  # noqa: E402

PHONE = re.compile(r"(?<!\d)1[3-9]\d{9}(?!\d)")
ID_CARD = re.compile(r"(?<!\d)\d{17}[\dXx](?!\d)")
EMAIL = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
API_KEY = re.compile(r"sk-[A-Za-z0-9_\-]{16,}")
BANK = re.compile(r"(?<!\d)\d{16,19}(?!\d)")
SKIP_DIRS = {".git", ".venv", "__pycache__", ".idea", "backup", "node_modules", ".pytest_cache"}
# 脱敏模块与它自己的测试里会写「示例号码」，不是真实数据，跳过
SKIP_FILES = {"core/privacy.py", "scripts/d7_pii_scan.py", "tests/test_privacy.py"}
TEXT_EXT = {".md", ".txt", ".json", ".jsonl", ".py", ".toml", ".example", ".csv", ".log"}


def find_hits(text):
    patterns = {
        "手机号": PHONE,
        "身份证": ID_CARD,
        "邮箱": EMAIL,
        "API Key": API_KEY,
        "银行卡": BANK,
    }
    hits = []
    for label, pattern in patterns.items():
        for match in pattern.findall(text):
            snippet = match if isinstance(match, str) else "".join(match)
            hits.append((label, scrub(snippet)))
    return hits


def scan_db():
    results = []
    if not os.path.exists(DB_PATH):
        return [("DB", "数据库不存在，跳过", [])]
    conn = get_conn()
    try:
        users = conn.execute("SELECT id, nickname FROM users").fetchall()
        for row in users:
            results.append((f"users#{row['id']}.nickname", row["nickname"], find_hits(row["nickname"])))
        messages = conn.execute("SELECT id, content FROM messages").fetchall()
        for row in messages:
            results.append((f"messages#{row['id']}.content", row["content"][:40], find_hits(row["content"])))
        analyses = conn.execute(
            "SELECT id, result_json, error_message FROM analyses"
        ).fetchall()
        for row in analyses:
            blob = f"{row['result_json'] or ''} {row['error_message'] or ''}"
            results.append((f"analyses#{row['id']}", blob[:40], find_hits(blob)))
    finally:
        conn.close()
    return results


def scan_files():
    results = []
    for root, dirs, files in os.walk(BASE_DIR):
        dirs[:] = [d for d in dirs if d not in SKIP_DIRS]
        for name in files:
            ext = os.path.splitext(name)[1].lower()
            if ext not in TEXT_EXT:
                continue
            path = os.path.join(root, name)
            try:
                text = open(path, encoding="utf-8", errors="ignore").read()
            except OSError:
                continue
            rel = os.path.relpath(path, BASE_DIR).replace(os.sep, "/")
            if rel in SKIP_FILES:
                continue
            hits = find_hits(text)
            if hits:
                results.append((rel, text[:0], hits))
    return results


def main():
    parser = argparse.ArgumentParser(description="隐私扫描：数据库 + 仓库文本 + 日志")
    parser.add_argument("--db-only", action="store_true", help="只扫数据库")
    args = parser.parse_args()

    print(f"数据库：{DB_PATH}")
    db_rows = scan_db()
    db_hits = [(where, hit) for where, _sample, hits in db_rows for hit in hits]
    file_rows = [] if args.db_only else scan_files()
    file_hits = [(where, hit) for where, _sample, hits in file_rows for hit in hits]

    print(f"\n== 数据库（{len(db_rows)} 处字段/记录）==")
    if db_hits:
        for where, (label, snippet) in db_hits:
            print(f"  [命中] {where} → {label} {snippet}")
    else:
        print("  未发现完整手机号 / 身份证 / 邮箱 / 银行卡 / Key")

    if not args.db_only:
        print(f"\n== 仓库文本（{len(file_rows)} 个文件命中）==")
        if file_hits:
            for where, (label, snippet) in file_hits:
                print(f"  [命中] {where} → {label} {snippet}")
        else:
            print("  未发现敏感串")

    total = len(db_hits) + len(file_hits)
    print(f"\n结论：{'存在 ' + str(total) + ' 处需要处理' if total else '通过（无真实个人信息、无泄露 Key）'}")
    return 1 if total else 0


if __name__ == "__main__":
    raise SystemExit(main())
