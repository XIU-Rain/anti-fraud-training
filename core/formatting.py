"""对话文本的 HTML 安全转义与风险证据高亮。

复盘页要把「证据原句」在对话里标出来，但对话内容来自用户和模型，
不能直接拼进 HTML。这里的做法是：整段先转义，再在转义后的文本里
定位证据词并套 <mark>，因此用户输入里的标签永远不会被执行。
"""

import html

SEVERITY_CLASSES = {
    "high": "evidence-high",
    "medium": "evidence-medium",
    "low": "evidence-low",
}


def escape_html(text):
    """把任意文本转成可安全嵌入 HTML 的字符串。"""
    return html.escape(str(text or ""), quote=True)


def _merge_spans(spans):
    """合并重叠或相邻的区间，避免 <mark> 互相嵌套。"""
    if not spans:
        return []

    ordered = sorted(spans)
    merged = [list(ordered[0])]
    for start, end in ordered[1:]:
        if start <= merged[-1][1]:
            merged[-1][1] = max(merged[-1][1], end)
        else:
            merged.append([start, end])
    return [(start, end) for start, end in merged]


def highlight_evidence(content, evidences, severity="low"):
    """返回转义后的 HTML，命中的证据原句用 <mark> 包裹。

    content 里出现的所有 HTML 都会被转义；只有本函数添加的
    <mark> 标签会生效，所以用户输入不会被当作 HTML 执行。
    """
    safe = escape_html(content)
    spans = []

    for evidence in evidences or []:
        needle = escape_html(evidence).strip()
        if not needle:
            continue
        start = safe.find(needle)
        while start != -1:
            spans.append((start, start + len(needle)))
            start = safe.find(needle, start + 1)

    css_class = SEVERITY_CLASSES.get(str(severity).lower(), "evidence-low")

    pieces = []
    cursor = 0
    for start, end in _merge_spans(spans):
        pieces.append(safe[cursor:start])
        pieces.append(f'<mark class="evidence {css_class}">{safe[start:end]}</mark>')
        cursor = end
    pieces.append(safe[cursor:])

    return "".join(pieces)
