#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""闸门④ 题型配比 · 双臂 A/B 实测撞出"批处理丢多选"缺陷后当天上线的闸门。

按请求规格核对批次中**通过前置硬闸**的题型数量：
多选整类丢失、数量对不上规格，当场暴露——避免"看起来出完了，实际少一类题"。
"""
from __future__ import annotations

from typing import Any, Dict, List, Optional


def check_batch(
    questions: List[Dict[str, Any]],
    requested: Dict[str, int],
    valid_qids: Optional[set] = None,
) -> List[Dict[str, Any]]:
    """核对有效题目的题型数量是否与请求规格一致。

    valid_qids：通过闸①②③硬校验的题目集合。配比必须数"活下来的"，
    否则会把已被拦下的坏题也算进配比，形成假阳性通过。
    """
    valid_qids = valid_qids if valid_qids is not None else {q["qid"] for q in questions}
    valid = [q for q in questions if q["qid"] in valid_qids]

    actual: Dict[str, int] = {}
    for q in valid:
        actual[q["type"]] = actual.get(q["type"], 0) + 1

    violations: List[Dict[str, Any]] = []
    for qtype, want in requested.items():
        got = actual.get(qtype, 0)
        if got == want:
            continue
        if got == 0:
            violations.append({
                "type": qtype,
                "requested": want,
                "actual": got,
                "reason": "题型整类丢失（批处理塌陷的典型症状）",
            })
        else:
            violations.append({
                "type": qtype,
                "requested": want,
                "actual": got,
                "reason": "题型数量与请求规格不符",
            })
    return violations
