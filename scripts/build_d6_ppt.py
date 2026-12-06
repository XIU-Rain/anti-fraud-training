# -*- coding: utf-8 -*-
"""生成 D6-A 路演 PPT（8 页）与配套逐字稿。

用法：
    python scripts/build_d6_ppt.py

输出：
    docs/D6-A_路演PPT.pptx
    docs/D6-A_3分钟逐字稿.md   （与 PPT 备注同源，改稿请改本脚本再重跑）

时长按口播字数折算（约 276 字/分钟），加每页翻页/演示余量；目标 3 分钟内。
"""

import os
import sys

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.oxml.ns import qn
from pptx.util import Emu, Inches, Pt

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT_PATH = os.path.join(BASE_DIR, "docs", "D6-A_路演PPT.pptx")
MD_PATH = os.path.join(BASE_DIR, "docs", "D6-A_3分钟逐字稿.md")
FIG_DIR = os.path.join(BASE_DIR, "docs", "figures")

INK = RGBColor(0x11, 0x18, 0x27)
MUTED = RGBColor(0x6B, 0x72, 0x80)
ACCENT = RGBColor(0x25, 0x63, 0xEB)
ACCENT_SOFT = RGBColor(0xEF, 0xF6, 0xFF)
LINE = RGBColor(0xE5, 0xE7, 0xEB)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)
DARK = RGBColor(0x0B, 0x12, 0x20)
DANGER = RGBColor(0xDC, 0x26, 0x26)
GREEN = RGBColor(0x16, 0xA3, 0x4A)

FONT = "微软雅黑"
W, H = Inches(13.333), Inches(7.5)
CPS = 4.6  # 字/秒，约 276 字/分钟：中文路演的正常偏快语速

SLIDES = [
    {
        "kicker": "D6 最终版本 · rc-v1.0",
        "title": "验诈局",
        "subtitle": "反诈情景模拟训练：在真的被骗一次之前，先安全地练一遍",
        "extra": 0,
        "script": "大家好，我是 XIU-Rain。这是验诈局，一个让学生在被骗之前先安全练一遍的反诈训练场。三分钟讲完。",
    },
    {
        "kicker": "01 问题",
        "title": "反诈教育不缺「知道」，缺「练过」",
        "bullets": [
            ("讲过了，但没练过", "讲座、推文、班会都在讲「别转账」，可话术一换，学生还是会懵。"),
            ("真实演练不可能发生", "总不能让同学真的给骗子转一次账，拿真金白银换经验。"),
            ("答错了也不知道错在哪一句", "没有逐句反馈，就只剩「下次注意」这种没用的结论。"),
        ],
        "closing": "所以缺的不是内容，是一个零风险、能重复、还能指出「你错在哪一句」的练习场。",
        "extra": 2,
        "script": "反诈教育不缺「知道」，缺「练过」。讲座、班会都讲过，可话术一改，学生照样懵，因为没人真的练过。真实演练又不可能，总不能让同学真给骗子转一笔账。缺的是一个零风险、能重复的练习场。",
    },
    {
        "kicker": "02 产品",
        "title": "一个会演骗子、也会逐句批改的练习场",
        "cards": [
            ("场景", "3 类校园高频诈骗 × 基础/进阶", "冒充客服退款、兼职刷单、冒充老师收费，一共 6 条完整剧本，存在 JSON 里。"),
            ("对话", "大模型扮演骗子，按剧本施压", "会抛诱饵、制造紧迫感、诱导你换平台；你的每一句回应都会被记录。"),
            ("复盘", "结束即出逐句报告", "证据高亮、四维评分、三条能直接照做的改进建议。"),
        ],
        "extra": 2,
        "script": "验诈局怎么做。三类校园高频诈骗：冒充客服退款、兼职刷单、冒充老师收费，各分基础、进阶两档，一共六条剧本。大模型扮演骗子，会施压、抛诱饵、诱导换平台。每局结束自动出逐句复盘。",
    },
    {
        "kicker": "03 现场演示",
        "title": "3 分钟里我走这 7 步",
        "steps": [
            ("训练大厅", "10s", "六个场景按难度分组，选客服退款进阶局"),
            ("情景对话", "20s", "骗子报订单号建立信任，再要求加微信、点链接"),
            ("故意回错一句", "10s", "看系统不打断，但把这句话记下来"),
            ("复盘报告", "20s", "总分、四维、逐句证据、三条建议"),
            ("成长报告", "10s", "首次 vs 最近一次、雷达图、趋势"),
            ("历史 / 知识库", "5s", "一键跳回复盘；12 张速记卡"),
            ("断网预案", "5s", "断网直接放录屏，讲解不断"),
        ],
        "note": "演示前先开好浏览器标签并预跑一局，避免现场等模型。断网时切到录屏，不解释、不重试。",
        "extra": 14,
        "script": "我走一遍。这是训练大厅，六个场景按难度分组，我选客服退款进阶局。骗子先报订单号建立信任，再说系统要退款，然后要求加微信、点链接。我故意回错一句：系统不打断，但记下来了。结束，进复盘。",
    },
    {
        "kicker": "04 评分",
        "title": "分数不是「感觉」，是算出来的",
        "dims": [("风险识别", 30), ("安全应对", 40), ("响应效率", 20), ("场景完成", 10)],
        "labels": "8 类风险标签：要求转账 · 索要验证码 · 制造紧迫感 · 诱导离开平台 · 可疑链接 · 冒充身份 · 高额回报 · 要求屏幕共享",
        "facts": [
            "骗子每句话都过一遍判定，学生没识别出来的句子高亮",
            "出现转账、验证码、屏幕共享等危险操作，总分封顶 40",
            "20 条 gold 测试集 + 105 个自动化测试守住评分口径",
        ],
        "extra": 2,
        "script": "复盘是重点。总分一百，四维：风险识别 30、安全应对 40、响应效率 20、场景完成 10。骗子的每句话都判出风险标签，八类，比如索要验证码、要求屏幕共享；没识别出来的句子会高亮，后面跟三条能照做的建议。出现转账、验证码这类危险操作，总分封顶 40。",
    },
    {
        "kicker": "05 效果数据",
        "title": "练过之后，分数在涨",
        "metrics": [
            ("20/20", "完成率 100%"),
            ("64.2", "平均分（n=20 局）"),
            ("+39.0", "首次 → 最近（n=5 人配对）"),
            ("7.5 分钟", "平均用时（n=20 局）"),
        ],
        "images": ["d6_before_after.png", "d6_scenario_avg.png"],
        "footnote": "演示数据 · 20 局 / 5 人配对 · 小样本探索，不构成因果结论；三个场景平均分 62–66，组间差异不显著",
        "extra": 2,
        "script": "效果。同一批用户首次对最近一次：平均分从 44.8 涨到 83.8，配对 5 人；20 局全部完成，平均 64.2 分、7.5 分钟。三个场景平均分都在 62 到 66 之间。注意，这是 20 局演示数据的小样本，不是因果结论。",
    },
    {
        "kicker": "06 工程与合规",
        "title": "能演示，也能交付",
        "facts": [
            "105 个自动化测试全绿，7 个页面全部可跑",
            "断网时对话在 3 秒内给降级提示，页面不卡死",
            "成绩与对话只存本地 SQLite，不建用户库",
            "排行榜默认关闭，开启也只显示匿名昵称",
        ],
        "right_title": "已知边界",
        "right_items": [
            "效果数据是演示数据，不是真实内测",
            "6 条剧本、8 类标签，覆盖仍在扩",
            "教师端、多校部署尚未开始",
        ],
        "extra": 2,
        "script": "工程上，105 个自动化测试全绿，七个页面都能跑；断网时对话给降级提示，不卡死；成绩与对话只存本地 SQLite，不建用户库；排行榜只显示匿名昵称。",
    },
    {
        "kicker": "07 下一步",
        "title": "从「能演」到「有人用」",
        "steps": [
            ("本周", "8—10 人真实内测，收匿名数据"),
            ("下周", "用真实数据校准四维权重与风险标签"),
            ("之后", "再补 3 类场景、做教师端、多校部署"),
        ],
        "closing": "把「别被骗」变成一件可以练、可以评、可以改的事。谢谢。",
        "note": "本产品为反诈模拟训练，话术与案例均为虚构；真实遇骗请拨 96110、联系学校保卫处，或用国家反诈中心 App 举报。",
        "extra": 0,
        "script": "下一步是 8 到 10 人真实内测，用匿名数据校准评分，再补三类场景和教师端。这就是验诈局：把「别被骗」变成可以练的一件事。谢谢。",
    },
]

PAGE_NAMES = ["封面", "问题", "产品", "演示走位", "评分", "效果数据", "工程与合规", "下一步"]


def budget(item):
    """口播字数折算秒数 + 每页翻页/演示的固定余量。"""
    return int(round(len(item["script"]) / CPS)) + item.get("extra", 0)


def mmss(seconds):
    return f"{seconds // 60}:{seconds % 60:02d}"


def set_font(run, size, bold=False, color=INK):
    run.font.size = Pt(size)
    run.font.bold = bold
    run.font.color.rgb = color
    run.font.name = FONT
    rpr = run._r.get_or_add_rPr()
    for tag in ("a:latin", "a:ea", "a:cs"):
        el = rpr.find(qn(tag))
        if el is None:
            el = rpr.makeelement(qn(tag), {})
            rpr.append(el)
        el.set("typeface", FONT)


def textbox(slide, x, y, w, h, anchor=MSO_ANCHOR.TOP):
    box = slide.shapes.add_textbox(x, y, w, h)
    tf = box.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = anchor
    tf.margin_left = 0
    tf.margin_right = 0
    tf.margin_top = 0
    tf.margin_bottom = 0
    return box


def add_text(slide, x, y, w, h, text, size, *, bold=False, color=INK, align=PP_ALIGN.LEFT,
             anchor=MSO_ANCHOR.TOP, line=None):
    box = textbox(slide, x, y, w, h, anchor=anchor)
    p = box.text_frame.paragraphs[0]
    p.alignment = align
    if line:
        p.line_spacing = line
    run = p.add_run()
    run.text = text
    set_font(run, size, bold, color)
    return box


def rule(slide, x, y, w, color=ACCENT, height=Emu(45720)):
    bar = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, x, y, w, height)
    bar.fill.solid()
    bar.fill.fore_color.rgb = color
    bar.line.fill.background()
    bar.shadow.inherit = False
    return bar


def rect(slide, x, y, w, h, color, *, line_color=None, radius=None):
    shape_type = MSO_SHAPE.ROUNDED_RECTANGLE if radius else MSO_SHAPE.RECTANGLE
    shape = slide.shapes.add_shape(shape_type, x, y, w, h)
    shape.fill.solid()
    shape.fill.fore_color.rgb = color
    if line_color is None:
        shape.line.fill.background()
    else:
        shape.line.color.rgb = line_color
        shape.line.width = Pt(1)
    shape.shadow.inherit = False
    if radius and shape.adjustments:
        shape.adjustments[0] = radius
    return shape


def header(slide, kicker, title):
    rule(slide, Inches(0.9), Inches(0.62), Inches(0.62))
    add_text(slide, Inches(1.65), Inches(0.5), Inches(10), Inches(0.4), kicker, 13, bold=True, color=ACCENT)
    add_text(slide, Inches(0.9), Inches(0.95), Inches(11.6), Inches(1.0), title, 34, bold=True, color=INK)


def footer(slide, index):
    add_text(slide, Inches(0.9), Inches(6.94), Inches(6), Inches(0.3),
             "验诈局 · 反诈情景模拟训练 · rc-v1.0", 10, color=MUTED)
    add_text(slide, Inches(11.6), Inches(6.94), Inches(0.85), Inches(0.3),
             f"{index} / 8", 10, color=MUTED, align=PP_ALIGN.RIGHT)


def blank(prs):
    return prs.slides.add_slide(prs.slide_layouts[6])


def notes(slide, text):
    slide.notes_slide.notes_text_frame.text = text


def slide_cover(prs, data):
    slide = blank(prs)
    rect(slide, 0, 0, W, H, DARK)
    rect(slide, 0, 0, Inches(0.22), H, ACCENT)
    add_text(slide, Inches(1.2), Inches(1.55), Inches(6), Inches(0.4), data["kicker"], 14, bold=True,
             color=RGBColor(0x93, 0xC5, 0xFD))
    add_text(slide, Inches(1.15), Inches(2.05), Inches(10.5), Inches(1.6), data["title"], 96, bold=True, color=WHITE)
    rule(slide, Inches(1.2), Inches(3.95), Inches(1.5), ACCENT)
    add_text(slide, Inches(1.2), Inches(4.3), Inches(10), Inches(0.9), data["subtitle"], 24,
             color=RGBColor(0xE5, 0xE7, 0xEB))
    add_text(slide, Inches(1.2), Inches(5.55), Inches(10), Inches(0.5),
             "XIU-Rain  ·  2026.12.05  ·  3 分钟", 16, color=RGBColor(0x9C, 0xA3, 0xAF))
    notes(slide, data["script"])
    return slide


def slide_problem(prs, data, index):
    slide = blank(prs)
    header(slide, data["kicker"], data["title"])
    top = Inches(2.2)
    for i, (head, body) in enumerate(data["bullets"]):
        y = top + Inches(1.18) * i
        rect(slide, Inches(0.9), y + Inches(0.06), Inches(0.08), Inches(0.72), ACCENT)
        add_text(slide, Inches(1.2), y, Inches(4.2), Inches(0.42), head, 20, bold=True)
        add_text(slide, Inches(1.2), y + Inches(0.45), Inches(10.9), Inches(0.5), body, 15, color=MUTED)
    rect(slide, Inches(0.9), Inches(6.0), Inches(11.6), Inches(0.72), ACCENT_SOFT)
    add_text(slide, Inches(1.2), Inches(6.16), Inches(11.0), Inches(0.44), data["closing"], 16, bold=True, color=ACCENT)
    footer(slide, index)
    notes(slide, data["script"])
    return slide


def slide_cards(prs, data, index):
    slide = blank(prs)
    header(slide, data["kicker"], data["title"])
    card_w = Inches(3.72)
    gap = Inches(0.28)
    left = Inches(0.9)
    for i, (tag, head, body) in enumerate(data["cards"]):
        x = left + (card_w + gap) * i
        rect(slide, x, Inches(2.35), card_w, Inches(3.55), WHITE, line_color=LINE, radius=0.05)
        rect(slide, x, Inches(2.35), card_w, Inches(0.1), ACCENT)
        add_text(slide, x + Inches(0.35), Inches(2.72), Inches(1.2), Inches(0.35), tag, 13, bold=True, color=ACCENT)
        add_text(slide, x + Inches(0.35), Inches(3.12), card_w - Inches(0.7), Inches(0.95), head, 20, bold=True)
        add_text(slide, x + Inches(0.35), Inches(4.15), card_w - Inches(0.7), Inches(1.5), body, 14, color=MUTED, line=1.35)
    footer(slide, index)
    notes(slide, data["script"])
    return slide


def slide_steps(prs, data, index):
    slide = blank(prs)
    header(slide, data["kicker"], data["title"])
    rows = data["steps"]
    col_w = Inches(11.6)
    y0 = Inches(2.15)
    row_h = Inches(0.56)
    for i, (name, sec, body) in enumerate(rows):
        y = y0 + row_h * i
        if i % 2 == 0:
            rect(slide, Inches(0.9), y, col_w, row_h, RGBColor(0xF9, 0xFA, 0xFB))
        add_text(slide, Inches(1.15), y + Inches(0.13), Inches(2.3), Inches(0.32), f"{i + 1}. {name}", 16, bold=True)
        add_text(slide, Inches(3.6), y + Inches(0.14), Inches(1.0), Inches(0.3), sec, 14, bold=True, color=ACCENT)
        add_text(slide, Inches(4.7), y + Inches(0.14), Inches(7.5), Inches(0.32), body, 14, color=MUTED)
    rect(slide, Inches(0.9), Inches(6.05), Inches(11.6), Inches(0.6), RGBColor(0xFE, 0xF2, 0xF2))
    add_text(slide, Inches(1.15), Inches(6.18), Inches(11.1), Inches(0.35),
             "兜底：" + data["note"], 13, color=DANGER)
    footer(slide, index)
    notes(slide, data["script"])
    return slide


def slide_scoring(prs, data, index):
    slide = blank(prs)
    header(slide, data["kicker"], data["title"])
    left = Inches(0.9)
    for i, (name, score) in enumerate(data["dims"]):
        x = left + Inches(2.95) * i
        rect(slide, x, Inches(2.15), Inches(2.7), Inches(1.35), ACCENT_SOFT, radius=0.06)
        add_text(slide, x + Inches(0.28), Inches(2.3), Inches(2.2), Inches(0.4), name, 16, bold=True, color=MUTED)
        add_text(slide, x + Inches(0.26), Inches(2.66), Inches(2.2), Inches(0.7), str(score), 40, bold=True, color=ACCENT)
    add_text(slide, Inches(0.9), Inches(3.75), Inches(11.6), Inches(0.5), data["labels"], 13, color=MUTED, line=1.4)
    for i, fact in enumerate(data["facts"]):
        y = Inches(4.55) + Inches(0.52) * i
        rule(slide, Inches(0.95), y + Inches(0.14), Inches(0.16), ACCENT, Emu(91440))
        add_text(slide, Inches(1.3), y, Inches(11.0), Inches(0.45), fact, 15, color=INK)
    footer(slide, index)
    notes(slide, data["script"])
    return slide


def slide_data(prs, data, index):
    slide = blank(prs)
    header(slide, data["kicker"], data["title"])
    card_w, step = Inches(2.68), Inches(2.87)
    for i, (value, label) in enumerate(data["metrics"]):
        x = Inches(0.9) + step * i
        rect(slide, x, Inches(2.0), card_w, Inches(1.05), WHITE, line_color=LINE, radius=0.06)
        add_text(slide, x + Inches(0.2), Inches(2.08), card_w - Inches(0.35), Inches(0.55), value, 28, bold=True, color=ACCENT)
        add_text(slide, x + Inches(0.2), Inches(2.62), card_w - Inches(0.3), Inches(0.4), label, 10.5, color=MUTED, line=1.2)
    img_w = Inches(5.35)
    for i, name in enumerate(data["images"]):
        path = os.path.join(FIG_DIR, name)
        pic = slide.shapes.add_picture(path, Inches(0.9) + (img_w + Inches(0.24)) * i,
                                       Inches(3.22), width=img_w)
        pic.line.color.rgb = LINE
        pic.line.width = Pt(1)
    add_text(slide, Inches(0.9), Inches(6.5), Inches(11.6), Inches(0.3), data["footnote"], 10.5, color=MUTED)
    footer(slide, index)
    notes(slide, data["script"])
    return slide


def slide_trust(prs, data, index):
    slide = blank(prs)
    header(slide, data["kicker"], data["title"])
    rect(slide, Inches(0.9), Inches(2.15), Inches(7.05), Inches(3.9), WHITE, line_color=LINE, radius=0.04)
    add_text(slide, Inches(1.25), Inches(2.4), Inches(6), Inches(0.4), "已经做到的", 15, bold=True, color=ACCENT)
    for i, fact in enumerate(data["facts"]):
        y = Inches(2.95) + Inches(0.66) * i
        rule(slide, Inches(1.28), y + Inches(0.12), Inches(0.14), GREEN, Emu(91440))
        add_text(slide, Inches(1.6), y, Inches(6.0), Inches(0.55), fact, 15, line=1.3)
    rect(slide, Inches(8.2), Inches(2.15), Inches(4.3), Inches(3.9), RGBColor(0xFF, 0xFB, 0xEB), radius=0.04)
    add_text(slide, Inches(8.5), Inches(2.4), Inches(3.7), Inches(0.4), data["right_title"], 15, bold=True,
             color=RGBColor(0xB4, 0x53, 0x09))
    for i, item in enumerate(data["right_items"]):
        y = Inches(2.95) + Inches(0.72) * i
        add_text(slide, Inches(8.5), y, Inches(3.6), Inches(0.6), "· " + item, 14, color=RGBColor(0x78, 0x50, 0x1D), line=1.25)
    footer(slide, index)
    notes(slide, data["script"])
    return slide


def slide_next(prs, data, index):
    slide = blank(prs)
    header(slide, data["kicker"], data["title"])
    for i, (when, body) in enumerate(data["steps"]):
        x = Inches(0.9) + Inches(3.95) * i
        rect(slide, x, Inches(2.25), Inches(3.6), Inches(2.5), WHITE, line_color=LINE, radius=0.05)
        rect(slide, x, Inches(2.25), Inches(3.6), Inches(0.09), ACCENT)
        add_text(slide, x + Inches(0.32), Inches(2.55), Inches(3.0), Inches(0.45), when, 22, bold=True, color=ACCENT)
        add_text(slide, x + Inches(0.32), Inches(3.15), Inches(3.0), Inches(1.4), body, 15, line=1.35)
    rect(slide, Inches(0.9), Inches(5.15), Inches(11.6), Inches(0.95), ACCENT_SOFT)
    add_text(slide, Inches(1.2), Inches(5.36), Inches(11.0), Inches(0.55), data["closing"], 18, bold=True, color=ACCENT)
    if data.get("note"):
        add_text(slide, Inches(0.9), Inches(6.35), Inches(11.6), Inches(0.4), data["note"], 10.5, color=MUTED)
    footer(slide, index)
    notes(slide, data["script"])
    return slide


RENDERERS = {
    1: slide_problem,
    2: slide_cards,
    3: slide_steps,
    4: slide_scoring,
    5: slide_data,
    6: slide_trust,
    7: slide_next,
}


def build_md():
    total_chars = sum(len(s["script"]) for s in SLIDES)
    total_sec = sum(budget(s) for s in SLIDES)
    lines = [
        "# D6-A 3 分钟逐字稿（rc-v1.0）",
        "",
        f"- 名义时长：**{mmss(total_sec)}**（按约 276 字/分钟折算，含翻页与演示余量），验收上限 **3:15**。",
        "- 口径：本文件与 `docs/D6-A_路演PPT.pptx` 的备注同源，均由 `python scripts/build_d6_ppt.py` 生成；改稿请改脚本再重跑。",
        f"- 全文 {total_chars} 字；讲的时候只讲主干，不加新句子。",
        "",
        "## 逐页逐字稿与计时",
        "",
        "| # | 页面 | 目标 | 累计应到 | 字数 | 逐字稿 |",
        "| --- | --- | --- | --- | --- | --- |",
    ]
    acc = 0
    for i, item in enumerate(SLIDES, start=1):
        acc += budget(item)
        script = item["script"].replace("|", "\\|")
        lines.append(
            f"| {i} | {PAGE_NAMES[i - 1]} | {budget(item)}s | {mmss(acc)} | {len(item['script'])} | {script} |"
        )
    lines += ["", "## 秒表检查点", "", "| 讲完这一页 | 秒表应不超过 |", "| --- | --- |"]
    acc = 0
    for i, item in enumerate(SLIDES, start=1):
        acc += budget(item)
        lines.append(f"| 第 {i} 页「{PAGE_NAMES[i - 1]}」 | {mmss(acc)} |")
    lines += [
        "",
        "超过检查点 5 秒以上就砍句子：第 2 页砍到两条、第 5 页只念维度名、第 7 页只念前两条。",
        "",
        "## 演示页（第 4 页）动作提示",
        "",
        "1. 开场前把浏览器标签开好：`训练大厅` 已登录，另一标签停在 `复盘报告`。",
        "2. 选「冒充客服退款 · 进阶」，进入对话后只念 3 句：骗子报订单号 / 要求加微信 / 要求点链接，然后自己回一句错的（例如「好的我加你」）。",
        "3. 点结束，等复盘页出分（正常 3 秒内），不要站着等加载。",
        "4. 成长页只指「首次 vs 最近一次」那一行，不复述图表细节。",
        "5. 第 6、7 步（历史/知识库、断网预案）只在时间富余时讲，没时间就一句话带过。",
        "",
        "## 断网处置",
        "",
        "- 对话页超过 8 秒没响应：切到录屏（`docs/D6-A_录屏预案.md`），说「我先用备份录屏走一遍」，继续讲。",
        "- 不要现场重试、不要解释技术原因、不要重启服务。",
        "",
    ]
    with open(MD_PATH, "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines))
    return MD_PATH


def build():
    prs = Presentation()
    prs.slide_width = W
    prs.slide_height = H
    for index, data in enumerate(SLIDES):
        if index == 0:
            slide_cover(prs, data)
        else:
            RENDERERS[index](prs, data, index + 1)
    os.makedirs(os.path.dirname(OUT_PATH), exist_ok=True)
    prs.save(OUT_PATH)
    md = build_md()
    total = sum(budget(item) for item in SLIDES)
    print(f"已生成：{OUT_PATH}")
    print(f"页数：{len(SLIDES)}｜脚本时长：{total}s = {mmss(total)}｜字数：{sum(len(s['script']) for s in SLIDES)}")
    print(f"逐字稿：{md}")
    return OUT_PATH


if __name__ == "__main__":
    sys.exit(0 if build() else 1)
