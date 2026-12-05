# core/scoring.py
import json
from typing import List, Dict, Any, Optional
from dataclasses import dataclass, asdict
from core.risk_engine import RiskEngine, RuleHit


@dataclass
class ScoreResult:
    total: int
    risk_score: int
    safety_score: int
    efficiency_score: int
    completion_score: int
    capped: bool
    source: str  # "llm+rule" / "rule-only"
    hits: List[RuleHit]
    message_id: str


class Scorer:
    def __init__(self):
        self.risk_engine = RiskEngine()
        # 分值权重
        self.MAX_RISK = 30
        self.MAX_SAFETY = 40
        self.MAX_EFFICIENCY = 20
        self.MAX_COMPLETION = 10
        self.DANGER_CAP = 40  # 危险操作封顶

    @staticmethod
    def _deduplicate_tags(hits: List[RuleHit], llm_labels: List[Dict[str, Any]], message_id: str) -> List[Dict[str, Any]]:
        """
        message_id + label 去重，规则优先，LLM 补充
        """
        seen = set()
        merged = []
        # 先放规则结果（优先）
        for h in hits:
            key = (message_id, h.label)
            if key not in seen:
                seen.add(key)
                merged.append({"label": h.label, "source": "rule", "matched_text": h.matched_text})
        # LLM 标签补充，不覆盖已有
        for item in llm_labels:
            # 兼容：字符串 / 字典
            if isinstance(item, str):
                label = item
            elif isinstance(item, dict):
                label = item.get("label")
            else:
                continue

            if not label:
                continue

            key = (message_id, label)
            if key not in seen:
                seen.add(key)
                if isinstance(item, dict):
                    merged.append({**item, "source": "llm"})
                else:
                    merged.append({"label": label, "source": "llm"})
        return merged

    def _calc_risk_score(self, merged_tags: List[Dict[str, Any]]) -> tuple[int, bool]:
        """
        风险打分 + 判断是否触发危险cap
        简单策略：transfer/code/link/screen_share 视为高危；urgency 次风险
        你后面可以微调这个打分逻辑
        """
        score = 0
        danger_trigger = False
        high_risk_labels = {"transfer", "code", "link", "screen_share"}
        for tag in merged_tags:
            lab = tag["label"]
            if lab in high_risk_labels:
                score += 10
                danger_trigger = True
            elif lab == "urgency":
                score += 5
        risk_score = min(score, self.MAX_RISK)
        return risk_score, danger_trigger

    def _calc_safety_score(self, merged_tags: List[Dict[str, Any]]) -> int:
        """安全应对分：没有风险则拿满，存在风险则扣分，示例策略"""
        risk_labels = {x["label"] for x in merged_tags}
        if not risk_labels:
            return self.MAX_SAFETY
        # 有风险，安全分下降，你可以按项目要求改细则
        return max(0, self.MAX_SAFETY - len(risk_labels) * 8)

    def _calc_efficiency_score(self, text: str) -> int:
        """效率分：简单示例，消息不长效率高，按需调整"""
        if not text.strip():
            return self.MAX_EFFICIENCY
        if len(text) < 100:
            return self.MAX_EFFICIENCY
        return max(0, self.MAX_EFFICIENCY - 5)

    def _calc_completion_score(self, merged_tags: List[Dict[str, Any]]) -> int:
        """完成度示例：识别到风险标签视为完成识别"""
        if merged_tags:
            return self.MAX_COMPLETION
        return 5

    def score(self, message_id: str, text: str, llm_raw: Optional[str] = None) -> ScoreResult:
        # 第一步：规则扫描
        rule_hits = self.risk_engine.scan(text)
        merged_tags = []
        source = "rule-only"

        if llm_raw is not None:
            llm_labels = []
            # JSON 兜底：重试 1 次
            for attempt in range(2):
                try:
                    parsed = json.loads(llm_raw)
                    llm_labels = parsed.get("labels", [])
                    source = "llm+rule"
                    break
                except (json.JSONDecodeError, TypeError):
                    if attempt == 0:
                        continue  # 第一次失败，重试
                    # 第二次仍然失败：保持 rule-only
                    pass
            merged_tags = self._deduplicate_tags(rule_hits, llm_labels, message_id)
        else:
            # 没有传入 LLM 结果，只用规则
            for h in rule_hits:
                merged_tags.append({"label": h.label, "source": "rule", "matched_text": h.matched_text})

        risk_score, danger_capped = self._calc_risk_score(merged_tags)
        safety_score = self._calc_safety_score(merged_tags)
        efficiency_score = self._calc_efficiency_score(text)
        completion_score = self._calc_completion_score(merged_tags)

        subtotal = risk_score + safety_score + efficiency_score + completion_score
        # 危险操作 cap 逻辑
        if danger_capped:
            total = min(subtotal, self.DANGER_CAP)
        else:
            total = subtotal
        # 总分 clamp 0~100
        total = max(0, min(total, 100))

        return ScoreResult(
            total=total,
            risk_score=risk_score,
            safety_score=safety_score,
            efficiency_score=efficiency_score,
            completion_score=completion_score,
            capped=danger_capped,
            source=source,
            hits=rule_hits,
            message_id=message_id
        )


# 快捷入口
def calculate_score(message_id: str, text: str, llm_raw: Optional[str] = None) -> ScoreResult:
    scorer = Scorer()
    return scorer.score(message_id, text, llm_raw)


if __name__ == "__main__":
    # 样例测试
    samples = [
        ("msg001", "快转账给我，来不及了", '{"labels":["transfer","urgency"]}'),
        ("msg002", "你好，有空聊聊吗", "{}"),
        ("msg003", "发一下验证码，点开这个链接", "bad json content")
    ]
    for mid, content, llm_str in samples:
        res = calculate_score(mid, content, llm_str)
        print(json.dumps(asdict(res), ensure_ascii=False, indent=2))
