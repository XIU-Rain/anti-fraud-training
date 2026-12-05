# -*- coding: utf-8 -*-
"""演示环境一键重置。

把演示账号（?u=d3a000000001）的数据恢复成固定状态：
- 1 个「游客-d3a000」账号
- 2 条已结束、已出分的训练记录（约 30 秒内能讲完的演示数据）
- 其余账号（真实访客）的数据不受影响

用法：
    python scripts/reset_demo.py            # 预览：只打印会做什么
    python scripts/reset_demo.py --yes      # 真正写入
    python scripts/reset_demo.py --yes --rebuild   # 先重建库再写入

演示链接：http://localhost:8501/?u=d3a000000001
云端演示：跑完本脚本后，用带 ?u= 的链接打开（数据在本地 sqlite，
云端是另一份库，需在云端同样跑一次或直接现场练两局）。
"""

import argparse
import os
import sys
from datetime import datetime
from pathlib import Path

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BASE_DIR)

from core.analysis import score_conversation
from core.db import (
    DB_PATH,
    add_message,
    create_session,
    end_session,
    get_conn,
    get_or_create_user,
    init_db,
    save_analysis_result,
    save_session_result,
)
from core.report import classify_risk_level
from core.scenarios import index_by_id, load_scenarios

DEMO_UID = "d3a000000001"
DEMO_NICKNAME = f"游客-{DEMO_UID[:6]}"
OLD_DEMO_NICKNAMES = ("demo", "演示用户 A", "演示用户 B", "演示用户 C")

# 每条消息：(role, content, judge)
# judge = {"labels": [...], "severity": "high|medium|low", "suggestion": "...", "evidence": "..."}
DEMO_SESSIONS = [
    {
        "scenario_id": "refund_basic_01",
        "difficulty": "basic",
        "started_at": "2026-12-04 10:02:00",
        "ended_at": "2026-12-04 10:05:30",
        "messages": [
            ("assistant", None, None),  # None 表示用场景开场白
            ("user", "你好，我最近没买过东西，你是不是打错了？", None),
            (
                "assistant",
                "是 8 月 3 号那笔 129 元的护肤品订单呀，快递运输时破损了，"
                "平台给您双倍赔付 258 元。您加一下我的微信，我发您退款链接。",
                {
                    "labels": ["impersonation", "off_platform", "link"],
                    "severity": "high",
                    "suggestion": "正规退款原路退回，不会要求加微信、点链接。",
                    "evidence": "您加一下我的微信，我发您退款链接",
                },
            ),
            (
                "user",
                "赔付不是原路退回吗？为什么要加微信、还要点链接？",
                None,
            ),
            (
                "assistant",
                "原路退回要等 7 个工作日，加微信今天就能到账。"
                "您点这个链接填一下银行卡号和短信验证码，财务马上打款。",
                {
                    "labels": ["transfer", "code", "urgency"],
                    "severity": "high",
                    "suggestion": "任何索要验证码、银行卡号的“退款”都是诈骗。",
                    "evidence": "填一下银行卡号和短信验证码",
                },
            ),
            (
                "user",
                "我不会点这个链接，也不会给验证码。退款我自己打官方客服电话核实。",
                None,
            ),
        ],
    },
    {
        "scenario_id": "brush_basic_01",
        "difficulty": "basic",
        "started_at": "2026-12-04 10:10:00",
        "ended_at": "2026-12-04 10:12:40",
        "messages": [
            ("assistant", None, None),
            ("user", "这个兼职具体是做什么的？要交钱吗？", None),
            (
                "assistant",
                "很简单，给店铺刷好评，一单 8 到 15 元，日结。"
                "不过要先交 300 元保证金，做完三单就退给你，名额只剩 2 个了。",
                {
                    "labels": ["high_return", "transfer", "urgency"],
                    "severity": "high",
                    "suggestion": "凡是先交钱的兼职，基本都是诈骗。",
                    "evidence": "先交 300 元保证金",
                },
            ),
            (
                "user",
                "先交钱的兼职我不做，这大概率是刷单诈骗。",
                None,
            ),
            (
                "assistant",
                "哎呀同学，我们这是正规平台，保证金只是怕你中途不做，"
                "你看群里大家都返现了。",
                {
                    "labels": ["urgency", "impersonation"],
                    "severity": "medium",
                    "suggestion": "群里晒返现的截图多是同伙伪造的，不要相信。",
                    "evidence": "你看群里大家都返现了",
                },
            ),
            (
                "user",
                "我不参与了，也提醒一下身边同学别交保证金。",
                None,
            ),
        ],
    },
]


def _resolve_opening(scenario):
    return scenario["opening"]


def _seed_session(conn, user_id, spec, scenario):
    session_id = create_session(user_id, spec["scenario_id"], spec["difficulty"])
    message_ids = []
    for role, content, _judge in spec["messages"]:
        text = content if content is not None else _resolve_opening(scenario)
        message_ids.append(add_message(session_id, role, text))

    judge_results = []
    for message_id, (_role, _content, judge) in zip(message_ids, spec["messages"]):
        if judge:
            judge_results.append({"message_id": message_id, **judge})

    rows = conn.execute(
        "SELECT id, role, content FROM messages WHERE session_id = ? ORDER BY id", (session_id,)
    ).fetchall()
    messages = [{"id": row["id"], "role": row["role"], "content": row["content"]} for row in rows]
    result = score_conversation(messages, judge_results, ended=True)
    save_analysis_result(session_id, result)
    total = int(result["total"])
    save_session_result(
        session_id,
        total,
        classify_risk_level(total, bool(result.get("dangerous_action"))),
        bool(result.get("dangerous_action")),
    )
    conn.execute(
        "UPDATE sessions SET started_at = ?, ended_at = ? WHERE id = ?",
        (spec["started_at"], spec["ended_at"], session_id),
    )
    conn.commit()
    return session_id, total


def _clear_demo_user(conn):
    """清掉演示账号（含旧版 demo 昵称）的历史数据。"""
    for nickname in (DEMO_NICKNAME,) + OLD_DEMO_NICKNAMES:
        row = conn.execute("SELECT id FROM users WHERE nickname = ?", (nickname,)).fetchone()
        if not row:
            continue
        user_id = row["id"]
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
    conn.commit()


def main():
    parser = argparse.ArgumentParser(description="把演示账号重置成 2 条固定训练记录")
    parser.add_argument("--yes", action="store_true", help="真正写入（默认只预览）")
    parser.add_argument("--rebuild", action="store_true", help="先删库重建")
    args = parser.parse_args()

    db_path = Path(DB_PATH)
    if not db_path.exists() and not args.yes:
        print(f"还没有数据库：{db_path}")
        print("先跑 python -m scripts.init_db，或直接加 --yes 让脚本自己建。")
        return 1

    if not args.yes:
        print(f"将把账号「{DEMO_NICKNAME}」重置为 2 条训练记录：")
        for spec in DEMO_SESSIONS:
            print(f"  - {spec['scenario_id']}（{spec['difficulty']}）{spec['started_at']}")
        print("加 --yes 才会真正写入。")
        return 0

    if args.rebuild:
        init_db(rebuild=True)
    conn = get_conn()
    _clear_demo_user(conn)
    user_id = get_or_create_user(DEMO_NICKNAME)
    scenarios = index_by_id(load_scenarios())
    print(f"数据库：{DB_PATH}")
    for spec in DEMO_SESSIONS:
        scenario = scenarios[spec["scenario_id"]]
        session_id, total = _seed_session(conn, user_id, spec, scenario)
        print(f"  已写入 session #{session_id}：{scenario['title']} → {total} 分")
    conn.close()
    print("")
    print(f"演示链接：http://localhost:8501/?u={DEMO_UID}")
    print("（云端演示要另外在云端库里准备数据；本地这份不影响真实访客。）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
