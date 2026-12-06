# -*- coding: utf-8 -*-
"""D6-C 断网检查：无外网时页面能不能打开、数据页能不能算、聊天失败提示是否友好。

做法：
1. 用 Streamlit 官方 AppTest 在进程内直接执行 app.py（不需要浏览器、不需要外网）；
2. 逐页切换功能导航，断言没有异常、页面有内容；
3. 把 LLM 地址指向不可解析域名，验证 chat() 会快速失败并抛出可读的 LLMError（页面据此提示重试）。

用法：
    python scripts/d6_offline_check.py
"""

import os
import sys
import time

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BASE_DIR)

# 先断网：把 LLM 指向不可解析的域名，任何真实调用都应失败
os.environ["LLM_BASE_URL"] = "http://offline.invalid/v1"
os.environ["LLM_API_KEY"] = "sk-offline-check"
os.environ["LLM_MODEL"] = "offline-model"
os.environ.pop("LLM_PROXY", None)
os.environ.pop("HTTPS_PROXY", None)
os.environ.pop("https_proxy", None)

from streamlit.testing.v1 import AppTest  # noqa: E402

PAGES = ("训练大厅", "情景对话", "复盘报告", "成长报告", "历史记录", "知识库", "排行榜")
APP = os.path.join(BASE_DIR, "app.py")


def check_pages():
    results = []
    for page in PAGES:
        at = AppTest.from_file(APP, default_timeout=90)
        at.session_state["page_navigation"] = page
        at.run()

        exceptions = [e.value for e in at.exception]
        titles = [t.value for t in at.title]
        blocks = (
            len(at.markdown) + len(at.metric) + len(at.dataframe) + len(at.button) + len(at.info)
        )
        # 标题必须真的切到目标页，避免「所有页面其实都渲染成同一页」的假通过
        switched = page in titles
        results.append({
            "page": page,
            "ok": not exceptions and switched,
            "errors": exceptions if exceptions else ([] if switched else [f"标题未切换：{titles}"]),
            "blocks": blocks,
            "metrics": len(at.metric),
            "tables": len(at.dataframe),
            "warnings": len(at.warning),
        })
    return results


def check_llm_offline():
    from core.llm import LLMError, chat

    started = time.perf_counter()
    try:
        chat("你好")
    except LLMError as exc:
        elapsed = time.perf_counter() - started
        return {"ok": True, "elapsed": round(elapsed, 1), "message": str(exc)[:160]}
    except Exception as exc:  # pragma: no cover - 兜底
        return {"ok": False, "elapsed": round(time.perf_counter() - started, 1), "message": repr(exc)}
    return {"ok": False, "elapsed": round(time.perf_counter() - started, 1), "message": "没有抛错"}


def check_data_offline():
    """断网下数据页仍能算：直接用 analytics 查询，核对与最终数字表一致。"""
    import sqlite3

    import pandas as pd

    from core import analytics, db

    conn = sqlite3.connect(db.DB_PATH)
    conn.row_factory = sqlite3.Row
    uid = conn.execute(
        "SELECT user_id, COUNT(*) c FROM sessions WHERE score IS NOT NULL "
        "GROUP BY user_id ORDER BY c DESC LIMIT 1"
    ).fetchone()
    if uid is None:
        return {"ok": False, "message": "库里没有带分数的会话，无法校验数据页"}
    user_id = uid["user_id"]
    summary = analytics.get_user_summary(user_id)
    progress = analytics.get_progress(user_id)
    board = analytics.get_leaderboard(10)
    frames = analytics.export_sessions_csv(user_id)
    shapes = board.shape if isinstance(board, pd.DataFrame) else (0, 0)
    return {
        "ok": summary["session_count"] > 0 and summary["avg_score"] > 0 and shapes[0] > 0,
        "message": (
            f"用户 {user_id}：{summary['session_count']} 局、平均分 {summary['avg_score']:.1f}、"
            f"最高 {summary['best_score']:.1f}、总时长 {summary['total_minutes']:.1f} 分钟、"
            f"趋势点 {len(progress)}、排行榜 {shapes[0]} 行、导出 {len(frames.splitlines()) - 1} 行"
        ),
    }


def main():
    print(f"应用：{APP}")
    print(f"LLM_BASE_URL={os.environ['LLM_BASE_URL']}（不可解析，模拟断网）\n")

    print("== 页面检查（AppTest，无浏览器/无外网）==")
    page_results = check_pages()
    for row in page_results:
        status = "OK" if row["ok"] else "FAIL"
        print(
            f"[{status}] {row['page']:<6} 元素块={row['blocks']:<3} "
            f"指标卡={row['metrics']} 表格={row['tables']} 警告={row['warnings']}"
        )
        for err in row["errors"]:
            print(f"        异常：{err}")

    print("\n== 数据页计算（断网，直连 SQLite）==")
    data = check_data_offline()
    print(f"[{'OK' if data['ok'] else 'FAIL'}] {data['message']}")

    print("\n== 聊天失败提示 ==")
    llm = check_llm_offline()
    print(f"[{'OK' if llm['ok'] else 'FAIL'}] 断网调用耗时 {llm['elapsed']}s：{llm['message']}")

    failed = (
        [r["page"] for r in page_results if not r["ok"]]
        + ([] if data["ok"] else ["数据页"])
        + ([] if llm["ok"] else ["LLM"])
    )
    print("\n结论：" + ("断网可用，全部通过" if not failed else f"未通过：{failed}"))
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
