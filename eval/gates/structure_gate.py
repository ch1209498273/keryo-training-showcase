#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""闸门① 结构校验 · 题库硬规则用代码执行，0 成本、100% 确定。

拦：单选多正解、多选正解不足 2 个、判断题选项非法、必填字段缺失、答案索引越界。
"""
from __future__ import annotations

from typing import Any, Dict, List

JUDGE_OPTIONS = ["正确", "错误"]
REQUIRED_FIELDS = ["qid", "type", "stem", "options", "answer", "explanation", "citations"]


def check_question(q: Dict[str, Any]) -> List[str]:
    """返回该题的结构违规列表；空列表 = 通过。"""
    violations: List[str] = []
    for field in REQUIRED_FIELDS:
        if field not in q or q[field] in (None, "", []):
            violations.append(f"缺少必填字段或为空: {field}")
    if violations:
        return violations  # 字段都不全，后续检查无意义

    qtype, options, answer = q["type"], q["options"], q["answer"]

    if qtype not in ("single", "multiple", "judge"):
        violations.append(f"未知题型: {qtype}")
        return violations

    if qtype == "judge":
        if options != JUDGE_OPTIONS:
            violations.append(f"判断题选项必须为 {JUDGE_OPTIONS}，实际为 {options}")
    else:
        if len(options) < 2:
            violations.append(f"选项数不足 2 个: {len(options)}")
        for idx in answer:
            if not isinstance(idx, int) or idx < 0 or idx >= len(options):
                violations.append(f"答案索引越界: {idx}")

    if qtype == "single" and len(answer) != 1:
        # 这就是当初让模型自查时拦不住的缺陷：嘴上说"已核对"，实际单选两个正确答案
        violations.append(f"单选题必须恰好 1 个正确答案，实际 {len(answer)} 个")
    if qtype == "multiple" and len(answer) < 2:
        violations.append(f"多选题必须至少 2 个正确答案，实际 {len(answer)} 个")

    return violations


def check_batch(questions: List[Dict[str, Any]]) -> Dict[str, List[str]]:
    """对一批题目逐题校验，返回 {qid: [违规...]}，只包含有违规的题。"""
    return {q["qid"]: vs for q in questions if (vs := check_question(q))}
