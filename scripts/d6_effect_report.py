# -*- coding: utf-8 -*-
"""D6-C 效果数据与图表（单一口径，图和数字都从这里出）。

从数据库算：完成率 / 平均用时 / 平均分 / 前后提升 / 各场景平均分，
输出两张 PNG（标注样本量 n）和 docs/D6-C_最终数字表.md。

用法：
    python scripts/d6_effect_report.py
"""

import json
import os
import sqlite3
import sys
from datetime import datetime

from PIL import Image, ImageDraw, ImageFont

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BASE_DIR)

from core.db import DB_PATH  # noqa: E402

OUT_DIR = os.path.join(BASE_DIR, "docs", "figures")
FONT_PATH = "C:/Windows/Fonts/msyh.ttc"
FONT_BOLD = "C:/Windows/Fonts/msyhbd.ttc"
def _scenario_names():
    """场景 id → 中文名，以 data/scenarios.json 为唯一来源。"""
    with open(os.path.join(BASE_DIR, "data", "scenarios.json"), encoding="utf-8") as fh:
        return {row["id"]: row["scam_type"] for row in json.load(fh)["scenarios"]}


SCENARIO_NAMES = _scenario_names()
COLOR_MAIN = (37, 99, 235)
COLOR_LIGHT = (147, 197, 253)
COLOR_TEXT = (31, 41, 55)
COLOR_MUTED = (107, 114, 128)
COLOR_GRID = (229, 231, 235)


def q(sql, params=()):
    conn = sqlite3.connect(f"file:{DB_PATH}?mode=ro", uri=True)
    conn.row_factory = sqlite3.Row
    try:
        return [dict(r) for r in conn.execute(sql, params)]
    finally:
        conn.close()


def collect():
    overall = q(
        """
        SELECT COUNT(*) AS total,
               SUM(CASE WHEN ended_at IS NOT NULL THEN 1 ELSE 0 END) AS finished,
               ROUND(AVG(CASE WHEN ended_at IS NOT NULL
                     THEN (julianday(ended_at) - julianday(started_at)) * 1440 END), 1) AS avg_min,
               ROUND(AVG(score), 1) AS avg_score,
               SUM(CASE WHEN score IS NOT NULL THEN 1 ELSE 0 END) AS scored
        FROM sessions
        """
    )[0]

    per_user = q(
        """
        SELECT s.user_id, u.nickname,
               COUNT(*) AS n,
               MIN(s.started_at) AS first_at,
               MAX(s.started_at) AS last_at
        FROM sessions s JOIN users u ON u.id = s.user_id
        WHERE s.score IS NOT NULL AND s.ended_at IS NOT NULL
        GROUP BY s.user_id HAVING COUNT(*) >= 2
        ORDER BY s.user_id
        """
    )

    pairs = []
    for row in per_user:
        first = q(
            "SELECT score FROM sessions WHERE user_id = ? AND score IS NOT NULL "
            "ORDER BY started_at, id LIMIT 1",
            (row["user_id"],),
        )[0]["score"]
        last = q(
            "SELECT score FROM sessions WHERE user_id = ? AND score IS NOT NULL "
            "ORDER BY started_at DESC, id DESC LIMIT 1",
            (row["user_id"],),
        )[0]["score"]
        pairs.append({"nickname": row["nickname"], "first": first, "last": last, "n": row["n"]})

    scenarios = q(
        """
        SELECT s.scenario_id,
               COUNT(*) AS n,
               ROUND(AVG(s.score), 1) AS avg_score
        FROM sessions s
        WHERE s.score IS NOT NULL
        GROUP BY s.scenario_id ORDER BY avg_score DESC
        """
    )
    return overall, pairs, scenarios


def font(size, bold=False):
    return ImageFont.truetype(FONT_BOLD if bold else FONT_PATH, size)


def text(draw, xy, content, size=20, fill=COLOR_TEXT, bold=False, anchor="la"):
    draw.text(xy, content, font=font(size, bold), fill=fill, anchor=anchor)


def rounded_bar(draw, box, fill):
    draw.rounded_rectangle(box, radius=8, fill=fill)


def chart_before_after(pairs, overall, path):
    width, height = 960, 560
    img = Image.new("RGB", (width, height), "white")
    draw = ImageDraw.Draw(img)

    n = len(pairs)
    first_avg = round(sum(p["first"] for p in pairs) / n, 1) if n else 0
    last_avg = round(sum(p["last"] for p in pairs) / n, 1) if n else 0
    delta = round(last_avg - first_avg, 1)

    text(draw, (48, 40), "训练前后分数对比", 34, bold=True)
    text(
        draw,
        (48, 88),
        f"首次 vs 最近一次（配对样本 n={n} 人）｜总样本 {overall['scored'] or 0} 局，"
        f"完成率 {round(100 * (overall['finished'] or 0) / (overall['total'] or 1), 1)}%",
        18,
        COLOR_MUTED,
    )

    base_y = 460
    top_y = 150
    left = 120
    bar_w = 200
    gap = 185

    for i, (label, value, color) in enumerate(
        [("首次平均", first_avg, COLOR_LIGHT), ("最近平均", last_avg, COLOR_MAIN)]
    ):
        x = left + i * (bar_w + gap)
        h = (value / 100) * (base_y - top_y)
        rounded_bar(draw, (x, base_y - h, x + bar_w, base_y), color)
        text(draw, (x + bar_w / 2, base_y - h - 42), f"{value}", 30, bold=True, anchor="ma")
        text(draw, (x + bar_w / 2, base_y + 14), label, 20, anchor="ma")

    draw.line([(60, base_y), (880, base_y)], fill=COLOR_GRID, width=2)

    text(
        draw,
        (left + bar_w + gap / 2, top_y + 70),
        f"{delta:+.1f}",
        34,
        COLOR_MAIN,
        bold=True,
        anchor="mm",
    )
    text(
        draw,
        (left + bar_w + gap / 2, top_y + 108),
        "分",
        18,
        COLOR_MUTED,
        anchor="mm",
    )
    text(draw, (width - 48, height - 34), "数据来源：data/app.db（演示数据）", 15, COLOR_MUTED, anchor="ra")
    img.save(path)
    return {"n": n, "first": first_avg, "last": last_avg, "delta": delta}


def chart_scenarios(scenarios, path):
    width, height = 960, 560
    img = Image.new("RGB", (width, height), "white")
    draw = ImageDraw.Draw(img)

    text(draw, (48, 40), "各场景平均分", 34, bold=True)
    total_n = sum(s["n"] for s in scenarios)
    text(draw, (48, 88), f"按场景分组｜样本量合计 n={total_n} 局", 18, COLOR_MUTED)

    left = 250
    bar_max = 520
    top = 160
    row_h = 96

    draw.line([(left, top - 20), (left, top + row_h * len(scenarios) + 6)], fill=COLOR_GRID, width=2)
    for i, row in enumerate(scenarios):
        y = top + i * row_h
        label = SCENARIO_NAMES.get(row["scenario_id"], row["scenario_id"] or "未标注")
        w = (row["avg_score"] / 100) * bar_max
        rounded_bar(draw, (left, y, left + w, y + 52), COLOR_MAIN)
        text(draw, (left - 20, y + 12), label, 22, anchor="ra")
        text(draw, (left + w + 16, y + 10), f'{row["avg_score"]} 分', 22, COLOR_TEXT, bold=True)
        text(draw, (left + w + 16, y + 38), f'n={row["n"]}', 16, COLOR_MUTED)

    text(draw, (width - 48, height - 34), "数据来源：data/app.db（演示数据）", 15, COLOR_MUTED, anchor="ra")
    img.save(path)


def write_numbers(overall, pairs, scenarios, ba, path):
    finished = overall["finished"] or 0
    total = overall["total"] or 0
    lines = [
        "# D6-C 最终数字表（PPT 以此为准）",
        "",
        f"- 生成时间：{datetime.now():%Y-%m-%d %H:%M}",
        f"- 数据来源：`data/app.db`（**演示数据**，非真实内测；小样本探索，不构成因果结论）",
        f"- 脚本：`python scripts/d6_effect_report.py`（数字与图表同源，改脚本后重跑即可）",
        "",
        "## 核心指标",
        "",
        "| 指标 | 数值 | 样本量 |",
        "| --- | --- | --- |",
        f"| 完成率 | {round(100 * finished / total, 1) if total else 0}% | {finished}/{total} 局 |",
        f"| 平均用时 | {overall['avg_min'] if overall['avg_min'] is not None else '—'} 分钟 | {finished} 局 |",
        f"| 平均分 | {overall['avg_score'] if overall['avg_score'] is not None else '—'} / 100 | {overall['scored']} 局 |",
        "",
        "## 前后提升（同一用户首次 vs 最近一次）",
        "",
        "| 指标 | 数值 | 样本量 |",
        "| --- | --- | --- |",
        f"| 首次平均分 | {ba['first']} | {ba['n']} 人 |",
        f"| 最近平均分 | {ba['last']} | {ba['n']} 人 |",
        f"| 提升 | {'+' if ba['delta'] >= 0 else ''}{ba['delta']} 分 | {ba['n']} 人 |",
        "",
        "## 分场景平均分",
        "",
        "| 场景 | 平均分 | 样本量 |",
        "| --- | --- | --- |",
    ]
    for row in scenarios:
        lines.append(
            f"| {SCENARIO_NAMES.get(row['scenario_id'], row['scenario_id'])} | "
            f"{row['avg_score']} | n={row['n']} |"
        )
    lines += [
        "",
        "## 配对明细（用于核对）",
        "",
        "| 用户 | 首次 | 最近 | 变化 |",
        "| --- | --- | --- | --- |",
    ]
    for p in pairs:
        lines.append(f"| {p['nickname']} | {p['first']} | {p['last']} | {p['last'] - p['first']:+.1f} |")
    lines += [
        "",
        "> 核对要点：本表由数据库直接算出，PPT 上的每个数字都应能在本表找到对应行。",
    ]
    with open(path, "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines) + "\n")


def check_numbers(overall, pairs, ba, scenarios):
    """核对已生成的数字表是否与当前数据库一致（PPT 数字防漂移）。"""
    path = os.path.join(OUT_DIR, "..", "D6-C_最终数字表.md")
    if not os.path.exists(path):
        return False, [f"数字表不存在：{path}"]
    text = open(path, encoding="utf-8").read()
    total = overall["total"] or 0
    expected = [
        f"{round(100 * (overall['finished'] or 0) / total, 1)}%",
        f"{overall['avg_min']} 分钟",
        f"{overall['avg_score']} / 100",
        f"| 首次平均分 | {ba['first']} |",
        f"| 最近平均分 | {ba['last']} |",
        f"| 提升 | {ba['delta']:+.1f} 分 |",
    ]
    for row in scenarios:
        expected.append(f"{row['avg_score']} | n={row['n']}")
    missing = [item for item in expected if item not in text]
    return not missing, missing


def main():
    import sys

    check_only = "--check" in sys.argv
    if not os.path.exists(DB_PATH):
        raise SystemExit(f"数据库不存在：{DB_PATH}，先跑 scripts/seed_demo.py")
    os.makedirs(OUT_DIR, exist_ok=True)

    overall, pairs, scenarios = collect()
    if check_only:
        ba = {"first": round(sum(p["first"] for p in pairs) / len(pairs), 1),
              "last": round(sum(p["last"] for p in pairs) / len(pairs), 1)}
        ba["delta"] = round(ba["last"] - ba["first"], 1)
        ok, missing = check_numbers(overall, pairs, ba, scenarios)
        print("数字表与数据库一致" if ok else f"不一致，缺少：{missing}")
        raise SystemExit(0 if ok else 1)
    if not pairs:
        raise SystemExit("没有「练过两次以上」的用户，前后对比图无法生成；先 seed_demo 生成多轮数据。")

    ba_path = os.path.join(OUT_DIR, "d6_before_after.png")
    sc_path = os.path.join(OUT_DIR, "d6_scenario_avg.png")
    ba = chart_before_after(pairs, overall, ba_path)
    chart_scenarios(scenarios, sc_path)

    numbers_path = os.path.join(OUT_DIR, "..", "D6-C_最终数字表.md")
    write_numbers(overall, pairs, scenarios, ba, numbers_path)

    finished = overall["finished"] or 0
    total = overall["total"] or 0
    print(f"完成率：{round(100 * finished / total, 1)}%（{finished}/{total} 局）")
    print(f"平均用时：{overall['avg_min']} 分钟")
    print(f"平均分：{overall['avg_score']}（n={overall['scored']} 局）")
    print(f"前后提升：{ba['first']} → {ba['last']}（{ba['delta']:+.1f} 分，n={ba['n']} 人）")
    for row in scenarios:
        print(f"  {SCENARIO_NAMES.get(row['scenario_id'], row['scenario_id'])}：{row['avg_score']}（n={row['n']}）")
    print(f"\n图表：{ba_path}\n      {sc_path}")
    print(f"数字表：{os.path.abspath(numbers_path)}")


if __name__ == "__main__":
    main()
