# -*- coding: utf-8 -*-
"""
scripts/d5_bench.py

D5-C 查询耗时基准：最近训练 / 报告 / 排行榜。

做法：临时库灌入 200 个用户 × 5 局 × 6 条消息（共 1000 局、6000 条消息），
对页面实际调用的查询函数各跑 20 次，统计 P50 / P95 / 最大值，P95 超过 100ms 即失败。

用法：
    python scripts/d5_bench.py            # 默认 1000 局
    python scripts/d5_bench.py --rows 300 # 小数据量冒烟
"""

import argparse
import os
import statistics
import sys
import tempfile
import time

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from core import db  # noqa: E402

SCENARIOS = [("phone_police", "hard"), ("fake_service", "medium"), ("fake_invest", "medium")]
THRESHOLD_MS = 100.0
REPEAT = 20


def seed(sessions_total, users_total=200, messages_per_session=6):
    """批量灌数据：单连接 executemany，避免上万次开关连接把基准跑成 I/O 测试。"""
    import json
    from datetime import datetime

    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    per_user = max(1, sessions_total // users_total)
    users = [(f"压测用户{u}", now) for u in range(users_total)]

    conn = db.get_conn()
    session_ids = []
    try:
        with conn:
            conn.executemany("INSERT INTO users (nickname, created_at) VALUES (?, ?)", users)
            user_ids = [row[0] for row in conn.execute("SELECT id FROM users ORDER BY id")]
            sessions = []
            for uid in user_ids[:users_total]:
                for s in range(per_user):
                    scenario_id, difficulty = SCENARIOS[(uid + s) % len(SCENARIOS)]
                    sessions.append((uid, scenario_id, difficulty, now, now))
            conn.executemany(
                "INSERT INTO sessions (user_id, scenario_id, difficulty, started_at, ended_at) "
                "VALUES (?, ?, ?, ?, ?)",
                sessions,
            )
            session_ids = [row[0] for row in conn.execute("SELECT id FROM sessions ORDER BY id")]

            messages = []
            for sid in session_ids:
                for m in range(messages_per_session):
                    role = "user" if m % 2 == 0 else "assistant"
                    messages.append((
                        sid, role,
                        f"第{m + 1}条消息：这是压测用的对话内容，长度接近真实发言。",
                        now,
                    ))
            conn.executemany(
                "INSERT INTO messages (session_id, role, content, created_at) VALUES (?, ?, ?, ?)",
                messages,
            )

            analyses = []
            scores = []
            for sid in session_ids:
                total = 40 + (sid * 7) % 60
                result = {
                    "risk_recognition": total // 3,
                    "safety_decision": total // 3,
                    "efficiency": total // 4,
                    "completion": total // 4,
                    "total": total,
                    "judge_results": [],
                    "dangerous_action": False,
                }
                analyses.append((
                    sid, "completed", total // 3, total // 3, total // 4, total // 4,
                    total, json.dumps(result, ensure_ascii=False), None, now, now,
                ))
                scores.append((total, "中风险" if total < 80 else "低风险", 0, sid))
            conn.executemany(
                "INSERT INTO analyses (session_id, status, risk_score, safety_score, "
                "efficiency_score, completion_score, total_score, result_json, error_message, "
                "created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                analyses,
            )
            conn.executemany(
                "UPDATE sessions SET score = ?, risk_level = ?, dangerous_action = ? WHERE id = ?",
                scores,
            )
    finally:
        conn.close()
    return session_ids


def percentile(values, pct):
    ordered = sorted(values)
    index = min(len(ordered) - 1, max(0, int(round((pct / 100) * (len(ordered) - 1)))))
    return ordered[index]


def timeit(fn, repeat=REPEAT):
    values = []
    for _ in range(repeat):
        start = time.perf_counter()
        fn()
        values.append((time.perf_counter() - start) * 1000)
    return {
        "p50": statistics.median(values),
        "p95": percentile(values, 95),
        "max": max(values),
    }


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("--rows", type=int, default=1000, help="总局数")
    args = parser.parse_args(argv)

    from core.analytics import (
        get_leaderboard,
        get_latest_dims,
        get_progress,
        get_user_summary,
        get_weakest_scenario,
    )

    tmpdir = tempfile.mkdtemp(prefix="d5bench_")
    db.DB_PATH = os.path.join(tmpdir, "bench.db")
    db.init_db(rebuild=True)
    db.ensure_analysis_table()

    session_ids = seed(args.rows)
    last_sid = session_ids[-1]

    checks = [
        ("最近训练 list_sessions", lambda: db.list_sessions(user_id=1)),
        ("报告 get_session", lambda: db.get_session(last_sid)),
        ("报告 get_analysis", lambda: db.get_analysis(last_sid)),
        ("排行榜 get_leaderboard", lambda: get_leaderboard(limit=10)),
        ("成长 get_user_summary", lambda: get_user_summary(1)),
        ("成长 get_latest_dims", lambda: get_latest_dims(1)),
        ("成长 get_weakest_scenario", lambda: get_weakest_scenario(1)),
        ("成长 get_progress", lambda: get_progress(1)),
    ]

    print(f"数据库：{db.DB_PATH}（{len(session_ids)} 局）")
    print(f"{'查询':<28}{'P50':>9}{'P95':>9}{'MAX':>9}  结果")
    failed = []
    for name, fn in checks:
        stats = timeit(fn)
        flag = "OK" if stats["p95"] < THRESHOLD_MS else "FAIL"
        if flag == "FAIL":
            failed.append(name)
        print(f"{name:<28}{stats['p50']:>8.2f}ms{stats['p95']:>8.2f}ms{stats['max']:>8.2f}ms  {flag}")

    print(f"\n阈值：P95 < {THRESHOLD_MS:.0f}ms")
    if failed:
        print("未达标：" + "、".join(failed))
        return 1
    print("全部达标。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
