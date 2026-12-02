# core/risk_engine.py
import re
from dataclasses import dataclass
from typing import List, Optional


@dataclass
class RuleHit:
    """单条规则命中结果"""
    label: str               # 标签：transfer / code / link / screen_share / urgency
    matched_text: str        # 匹配到的原文片段
    confidence: float = 1.0  # 规则匹配置信度，规则命中默认1.0


class RiskEngine:
    def __init__(self):
        # 否定词：出现这些词，取消本条命中（防误杀，如“不要转账”“别发链接”）
        self.neg_words = {"不要", "别", "禁止", "请勿", "不要给", "不要发", "不用", "不必"}

        # 规则配置：标签 + 正则表达式
        self.rules = [
            {
                "label": "transfer",
                "pattern": re.compile(r"(转账|汇款|转钱|发红包|收款|银行卡号|支付宝|微信转账)", re.IGNORECASE)
            },
            {
                "label": "code",
                "pattern": re.compile(r"(验证码|校验码|短信码|一次性密码|pin码)", re.IGNORECASE)
            },
            {
                "label": "link",
                "pattern": re.compile(r"(https?://|www\.|点击链接|打开链接)", re.IGNORECASE)
            },
            {
                "label": "screen_share",
                "pattern": re.compile(r"(共享屏幕|屏幕共享|远程协助|远程控制)", re.IGNORECASE)
            },
            {
                "label": "urgency",
                "pattern": re.compile(r"(马上|立刻|抓紧|赶紧|限时|马上处理|来不及)", re.IGNORECASE)
            }
        ]

    def _has_negation(self, text: str, match_start: int, match_end: int) -> bool:
        """
        在匹配片段附近检查否定词：
        在匹配文本前后 30 字符窗口找否定词，找到就判定为否定，排除误杀
        """
        window_start = max(0, match_start - 30)
        window_end = min(len(text), match_end + 30)
        context = text[window_start:window_end]
        return any(neg in context for neg in self.neg_words)

    def scan(self, text: str) -> List[RuleHit]:
        """
        主入口：扫描一段文本，返回所有有效的规则命中
        :param text: 用户消息文本
        :return: RuleHit 列表
        """
        hits: List[RuleHit] = []
        if not isinstance(text, str) or len(text.strip()) == 0:
            return hits

        for rule in self.rules:
            pattern = rule["pattern"]
            label = rule["label"]
            for m in pattern.finditer(text):
                if self._has_negation(text, m.start(), m.end()):
                    continue  # 有否定词，跳过这条命中
                hit = RuleHit(
                    label=label,
                    matched_text=m.group(),
                    confidence=1.0
                )
                hits.append(hit)
        return hits


# 对外暴露一个快捷函数，方便 scoring 直接调用
def scan_risk(text: str) -> List[RuleHit]:
    engine = RiskEngine()
    return engine.scan(text)


if __name__ == "__main__":
    # 本地自测示例
    test_cases = [
        "快给我转账，来不及了",
        "不要转账，谨防诈骗",
        "发一下验证码",
        "我们共享屏幕操作一下",
        "这个链接你点开看看",
        "有空再聊，不急"
    ]
    for s in test_cases:
        res = scan_risk(s)
        print(f"输入：{s}")
        print(f"命中：{res}\n")
