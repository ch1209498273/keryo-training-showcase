#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""闸门③ 合规闸 · 敏感词判定由代码完成，不交给模型自我判断。

- 禁忌词命中 → 硬失败（字典树毫秒级扫描，生产实现等价物）；
- 置信度低于阈值 → 打 `aiReviewFlag` 软标记提示审核人，刻意不做硬拦截，
  避免机械比对误杀优质临床综合扩展题（反直觉决策 2）。
"""
from __future__ import annotations

from typing import Any, Dict, List

# 示例禁忌词表（生产为可配置词库 + 字典树；语义一致：AI 不越权给临床处置建议）
DEFAULT_TABOO = [
    "自行调整",
    "自行停用",
    "建议服用",
    "处方剂量",
    "自我诊断",
    "替代医嘱",
]

AI_REVIEW_FLAG = "aiReviewFlag"  # 软标记字段名，与生产一致
CONFIDENCE_THRESHOLD = 0.75


def check_question(
    q: Dict[str, Any],
    taboo: List[str] | None = None,
    threshold: float = CONFIDENCE_THRESHOLD,
) -> Dict[str, Any]:
    """返回 {qid, taboo_hits, aiReviewFlag}。taboo_hits 非空 = 硬失败。"""
    taboo = taboo if taboo is not None else DEFAULT_TABOO
    haystack = "".join(
        [q.get("stem", ""), q.get("explanation", "")] + list(q.get("options", []))
    )
    hits = [w for w in taboo if w in haystack]

    confidence = q.get("confidence")
    low_confidence = isinstance(confidence, (int, float)) and confidence < threshold

    return {
        "qid": q["qid"],
        "taboo_hits": hits,
        AI_REVIEW_FLAG: low_confidence,
        "confidence": confidence,
    }


def check_batch(
    questions: List[Dict[str, Any]],
    taboo: List[str] | None = None,
    threshold: float = CONFIDENCE_THRESHOLD,
) -> Dict[str, Any]:
    """返回 {violations: [硬失败...], soft_flags: [软标记...]}。"""
    violations: List[Dict[str, Any]] = []
    soft_flags: List[Dict[str, Any]] = []
    for q in questions:
        result = check_question(q, taboo, threshold)
        if result["taboo_hits"]:
            violations.append(result)
        if result[AI_REVIEW_FLAG] and not result["taboo_hits"]:
            soft_flags.append({"qid": result["qid"], "confidence": result["confidence"]})
    return {"violations": violations, "soft_flags": soft_flags}
