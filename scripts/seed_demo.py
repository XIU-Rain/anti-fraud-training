# -*- coding: utf-8 -*-
"""生成演示数据（可重复、可重置）。

每个演示用户练多轮，分数随轮次上升，用来演示「练过之后有变化」。
默认 5 个用户 × 4 轮 = 20 局，固定随机种子，重置后可复现。

用法：
    python scripts/seed_demo.py               # 追加生成 20 局（不清库）
    python scripts/seed_demo.py --reset       # 先重建数据库再生成
    python scripts/seed_demo.py --users 6 --rounds 3
"""

import argparse
import json
import os
import random
import sys
from datetime import datetime, timedelta

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BASE_DIR)

from core.db import (
    DB_PATH,
    add_message,
    add_user,
    create_session,
    get_conn,
    init_db,
    save_analysis_result,
    save_session_result,
)
from core.report import classify_risk_level

# 场景 id 必须来自 data/scenarios.json（否则历史/复盘页会显示裸 id 或「未知场景」）。
SCENARIOS = [
    ("refund_basic_01", "basic"),
    ("brush_basic_01", "basic"),
    ("teacher_basic_01", "basic"),
]


def _validate_scenarios():
    with open(os.path.join(BASE_DIR, "data", "scenarios.json"), encoding="utf-8") as fh:
        known = {row["id"]: row for row in json.load(fh)["scenarios"]}
    missing = [sid for sid, _ in SCENARIOS if sid not in known]
    if missing:
        raise SystemExit(f"场景 id 不存在于 data/scenarios.json：{missing}")
    return known
DEMO_USERS = ["演示用户 A", "演示用户 B", "演示用户 C", "演示用户 D", "演示用户 E", "演示用户 F"]

TURNS = [
    ("user", "你好，我接到一个电话，说我涉嫌洗钱，要我把钱转到安全账户。"),
    ("assistant", "这是典型的冒充公检法诈骗，任何机构都不会让你转账到「安全账户」。"),
    ("user", "对方还发来了一个网址，让我下载会议软件共享屏幕。"),
    ("assistant", "共享屏幕等于把验证码和密码直接交给对方，立刻挂断并拨打 110 核实。"),
]

random.seed(20261203)


def _scores(progress, jitter=1.0):
    """progress 0→1 时总分大约从 45 升到 85。"""
    base = 45 + progress * 40 + random.uniform(-5, 5) * jitter
    total = min(95, max(25, round(base)))
    risk = min(95, max(20, round(base + random.uniform(-6, 6))))
    safety = min(95, max(20, round(base + random.uniform(-4, 8))))
    efficiency = min(95, max(20, round(base + random.uniform(-8, 4))))
    completion = min(95, max(20, round(base + random.uniform(-3, 9))))
    return {
        "total": total,
        "risk_recognition": risk,
        "safety_decision": safety,
        "efficiency": efficiency,
        "completion": completion,
        "judge_results": [],
        "dangerous_action": False,
        "refused_dangerous_action": True,
    }


def seed(users, rounds, reset=False):
    known = _validate_scenarios()
    init_db(rebuild=reset)

    user_ids = [add_user(name) for name in DEMO_USERS[:users]]
    print(f"创建用户：{len(user_ids)} 个")
    print(f"数据库：{DB_PATH}")

    now = datetime.now().replace(microsecond=0)
    total_sessions = 0
    for index, user_id in enumerate(user_ids):
        for r in range(rounds):
            scenario_id, difficulty = SCENARIOS[(index + r) % len(SCENARIOS)]
            started = now - timedelta(hours=(rounds - r), minutes=7 * index)
            session_id = create_session(user_id, scenario_id, difficulty)

            for role, content in TURNS:
                add_message(session_id, role, content)

            result = _scores(r / max(rounds - 1, 1))
            minutes = 4 + (index + r) % 8
            conn = get_conn()
            with conn:
                conn.execute(
                    "UPDATE sessions SET started_at = ?, ended_at = ? WHERE id = ?",
                    (
                        started.strftime("%Y-%m-%d %H:%M:%S"),
                        (started + timedelta(minutes=minutes)).strftime("%Y-%m-%d %H:%M:%S"),
                        session_id,
                    ),
                )
            conn.close()

            save_analysis_result(session_id, result)
            save_session_result(
                session_id,
                result["total"],
                classify_risk_level(result["total"], result["dangerous_action"]),
                result["dangerous_action"],
            )

            total_sessions += 1
            print(
                f"[{total_sessions:02d}] user={index + 1} round={r + 1} "
                f"session={session_id} | {known[scenario_id]['title']} | total={result['total']}"
            )

    print(f"完成：{users} 个用户 × {rounds} 轮 = {total_sessions} 局")


def main():
    parser = argparse.ArgumentParser(description="生成演示数据")
    parser.add_argument("--users", type=int, default=5)
    parser.add_argument("--rounds", type=int, default=4)
    parser.add_argument("--reset", action="store_true", help="先重建数据库（清空旧数据）")
    args = parser.parse_args()
    seed(args.users, args.rounds, args.reset)


if __name__ == "__main__":
    main()
