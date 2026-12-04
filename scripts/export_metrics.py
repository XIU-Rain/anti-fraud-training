# -*- coding: utf-8 -*-
"""
scripts/export_metrics.py

D5-C 内测数据表：完成率、平均用时、平均分（整体 + 按用户）。

口径：
- 总对局 = sessions 全部行
- 完成局 = ended_at 非空
- 完成率 = 完成局 / 总对局
- 平均用时 = 完成局 (ended_at - started_at) 的均值（分钟，四舍五入 1 位）
- 平均分 = score 非空的会话的均值（100 分制）
- 复盘成功率 = analyses.status='completed' 的会话数 / 完成局

用法：
    python scripts/export_metrics.py                  # 打印 + 写 reports/内测数据表_YYYYMMDD.csv
    python scripts/export_metrics.py --out xx.md      # 同时写 Markdown 表
"""

import argparse
import csv
import os
import sqlite3
import sys
from datetime import datetime

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from core.db import DB_PATH  # noqa: E402


QUERY_OVERALL = """
SELECT
    COUNT(*)                                              AS total_sessions,
    SUM(CASE WHEN ended_at IS NOT NULL THEN 1 ELSE 0 END) AS finished_sessions,
    ROUND(AVG(CASE WHEN ended_at IS NOT NULL
                   THEN (julianday(ended_at) - julianday(started_at)) * 24 * 60 END), 1) AS avg_minutes,
    ROUND(AVG(score), 1)                                  AS avg_score,
    SUM(CASE WHEN score IS NOT NULL THEN 1 ELSE 0 END)    AS scored_sessions
FROM sessions
"""

QUERY_USERS = """
SELECT
    u.id                                                  AS user_id,
    u.nickname                                            AS 用户,
    COUNT(s.id)                                           AS 总对局,
    SUM(CASE WHEN s.ended_at IS NOT NULL THEN 1 ELSE 0 END) AS 完成局,
    ROUND(100.0 * SUM(CASE WHEN s.ended_at IS NOT NULL THEN 1 ELSE 0 END)
          / NULLIF(COUNT(s.id), 0), 1)                    AS 完成率,
    ROUND(AVG(CASE WHEN s.ended_at IS NOT NULL
                   THEN (julianday(s.ended_at) - julianday(s.started_at)) * 24 * 60 END), 1) AS 平均用时分钟,
    ROUND(AVG(s.score), 1)                                AS 平均分,
    SUM(COALESCE(s.dangerous_action, 0))                  AS 危险操作次数
FROM users u
LEFT JOIN sessions s ON s.user_id = u.id
GROUP BY u.id
ORDER BY u.id
"""

QUERY_ANALYSIS = """
SELECT
    SUM(CASE WHEN a.status = 'completed' THEN 1 ELSE 0 END) AS done,
    SUM(CASE WHEN a.status = 'failed' THEN 1 ELSE 0 END)    AS failed,
    COUNT(a.session_id)                                     AS recorded
FROM analyses a
JOIN sessions s ON s.id = a.session_id
WHERE s.ended_at IS NOT NULL
"""


def fetch():
    if not os.path.exists(DB_PATH):
        raise SystemExit(f"数据库不存在：{DB_PATH}（先完成一局训练再来导出）")
    conn = sqlite3.connect(f"file:{DB_PATH}?mode=ro", uri=True)
    conn.row_factory = sqlite3.Row
    try:
        overall = dict(conn.execute(QUERY_OVERALL).fetchone())
        users = [dict(row) for row in conn.execute(QUERY_USERS)]
        analysis = dict(conn.execute(QUERY_ANALYSIS).fetchone())
    finally:
        conn.close()
    return overall, users, analysis


def ratio(part, whole):
    return round(100.0 * part / whole, 1) if whole else 0.0


def build_rows(overall, users, analysis):
    finished = overall["finished_sessions"] or 0
    total = overall["total_sessions"] or 0
    done = analysis["done"] or 0
    failed = analysis["failed"] or 0
    summary = [
        {"指标": "总对局", "值": total},
        {"指标": "完成局", "值": finished},
        {"指标": "完成率", "值": f"{ratio(finished, total)}%"},
        {"指标": "平均用时（分钟）", "值": overall["avg_minutes"] if overall["avg_minutes"] is not None else "—"},
        {"指标": "平均分", "值": overall["avg_score"] if overall["avg_score"] is not None else "—"},
        {"指标": "已评分局数", "值": overall["scored_sessions"] or 0},
        {"指标": "复盘已完成", "值": done},
        {"指标": "复盘失败", "值": failed},
        {"指标": "复盘成功率", "值": f"{ratio(done, finished)}%"},
    ]
    return summary, users


def write_csv(path, summary, users):
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, "w", newline="", encoding="utf-8-sig") as fh:
        writer = csv.writer(fh)
        writer.writerow(["汇总指标", "值"])
        for row in summary:
            writer.writerow([row["指标"], row["值"]])
        writer.writerow([])
        columns = ["用户", "总对局", "完成局", "完成率", "平均用时分钟", "平均分", "危险操作次数"]
        writer.writerow(columns)
        for row in users:
            writer.writerow([row.get(col) if row.get(col) is not None else "—" for col in columns])


def write_markdown(path, summary, users):
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    lines = [f"# 内测数据表（{datetime.now():%Y-%m-%d}）", "", "## 汇总", "", "| 指标 | 值 |", "| --- | --- |"]
    lines += [f"| {row['指标']} | {row['值']} |" for row in summary]
    lines += ["", "## 按用户", "", "| 用户 | 总对局 | 完成局 | 完成率 | 平均用时(min) | 平均分 | 危险操作 |",
              "| --- | --- | --- | --- | --- | --- | --- |"]
    for row in users:
        lines.append(
            f"| {row['用户']} | {row['总对局']} | {row['完成局']} | {row['完成率'] or 0}% | "
            f"{row['平均用时分钟'] if row['平均用时分钟'] is not None else '—'} | "
            f"{row['平均分'] if row['平均分'] is not None else '—'} | {row['危险操作次数']} |"
        )
    with open(path, "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines) + "\n")


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", help="Markdown 输出路径")
    parser.add_argument("--csv", help="CSV 输出路径")
    args = parser.parse_args(argv)

    overall, users, analysis = fetch()
    summary, users = build_rows(overall, users, analysis)

    for row in summary:
        print(f"{row['指标']}：{row['值']}")
    print()
    header = ["用户", "总对局", "完成局", "完成率", "平均用时分钟", "平均分", "危险操作次数"]
    print(" | ".join(header))
    for row in users:
        print(" | ".join(str(row.get(col) if row.get(col) is not None else "—") for col in header))

    stamp = datetime.now().strftime("%Y%m%d")
    csv_path = args.csv or os.path.join(PROJECT_ROOT, "reports", f"内测数据表_{stamp}.csv")
    write_csv(csv_path, summary, users)
    print(f"\nCSV 已写入：{csv_path}")
    if args.out:
        write_markdown(args.out, summary, users)
        print(f"Markdown 已写入：{args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
