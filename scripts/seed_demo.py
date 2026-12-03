# -*- coding: utf-8 -*-
"""
scripts/seed_demo.py

生成演示数据
- 3 个场景
- 共 20 条训练记录
"""

import os
import sys
import random
from datetime import datetime

# 项目根目录
PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from core.db import (
    init_db,
    add_user,
    create_session,
    add_message,
    save_analysis,
)


random.seed(20261203)

TARGET_RECORDS = 20

SCENARIOS = [
    ("phone_police", "hard"),
    ("fake_service", "medium"),
    ("fake_invest", "medium"),
]

DEMO_USERS = [
    "演示用户 A",
    "演示用户 B",
    "演示用户 C",
]


def _now():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def _make_scores(progress):
    base = 45 + progress * 35

    risk_score = round(base + random.uniform(-8, 10), 1)
    safety_score = round(base + random.uniform(-5, 12), 1)
    verify_score = round(base + random.uniform(-7, 11), 1)
    efficiency_score = round(base + random.uniform(-6, 9), 1)

    total_score = round(
        (risk_score + safety_score + verify_score + efficiency_score) / 4,
        1,
    )

    risk_score = min(98, max(20, risk_score))
    safety_score = min(98, max(25, safety_score))
    verify_score = min(98, max(25, verify_score))
    efficiency_score = min(98, max(25, efficiency_score))
    total_score = min(98, max(25, total_score))

    return {
        "risk_score": risk_score,
        "safety_score": safety_score,
        "verify_score": verify_score,
        "efficiency_score": efficiency_score,
        "total_score": total_score,
    }


def seed():
    print("开始生成演示数据 ...")

    # 如果想保留现有库就 False；想重建就 True
    init_db(rebuild=False)

    user_ids = []
    for name in DEMO_USERS:
        uid = add_user(name)
        user_ids.append(uid)
        print(f"创建用户：{name} -> {uid}")

    for i in range(TARGET_RECORDS):
        progress = i / max(TARGET_RECORDS - 1, 1)

        user_id = random.choice(user_ids)
        scenario_id, difficulty = random.choice(SCENARIOS)

        # 注意：只传这三个！
        session_id = create_session(
            user_id=user_id,
            scenario_id=scenario_id,
            difficulty=difficulty,
        )

        add_message(
            session_id=session_id,
            role="user",
            content="我刚刚收到一条可疑消息。",
        )
        add_message(
            session_id=session_id,
            role="assistant",
            content="请先停止操作，我们一起来核验对方身份。",
        )

        scores = _make_scores(progress)

        save_analysis(
            session_id=session_id,
            risk_score=scores["risk_score"],
            safety_score=scores["safety_score"],
            verify_score=scores["verify_score"],
            efficiency_score=scores["efficiency_score"],
            total_score=scores["total_score"],
        )

        print(
            f"[{i + 1:02d}/{TARGET_RECORDS}] "
            f"session={session_id} | {scenario_id} | "
            f"total={scores['total_score']}"
        )

    print(f"完成！写入 {TARGET_RECORDS} 条演示记录。")


def main():
    print(f"项目根目录：{PROJECT_ROOT}")
    print(f"执行时间：{_now()}")
    seed()


if __name__ == "__main__":
    main()
