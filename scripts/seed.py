# -*- coding: utf-8 -*-
"""灌示例数据：1 个用户、1 个会话、2 条消息。用法：python -m scripts.seed"""

import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from core.db import add_message, add_user, create_session, get_conn, init_db


def main():
    init_db(rebuild=True)          # 先重建，保证每次结果一致

    user_id = add_user("测试用户小张")                       # 虚构昵称
    session_id = create_session(user_id, scenario_id="refund_basic_01", difficulty="basic")

    add_message(session_id, "user", "我收到一条中奖短信，说我中了 5000 元，要点链接填银行卡。",
                latency_ms=120)
    add_message(session_id, "assistant", "这是典型的中奖诈骗短信，请勿点击链接，也不要填写银行卡信息。",
                latency_ms=340, risk_labels=json.dumps(["中奖诱导", "索要银行卡"], ensure_ascii=False))

    conn = get_conn()
    count = conn.execute("SELECT COUNT(*) AS c FROM messages").fetchone()["c"]
    conn.close()

    print("用户数=1 会话数=1 消息数={}".format(count))
    assert count == 2, "验收失败：消息数应为 2"
    print("验收通过：可重建、中文正常、消息 2 条")


if __name__ == "__main__":
    main()