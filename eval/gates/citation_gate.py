#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""闸门② 引用逐字比对 · 不信模型的自述承诺，以代码匹配为准。

拦：引用的 quote 去空白后不是所引讲义切片原文的逐字子串（编造出处、半真半假）。
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List

DATA_DIR = Path(__file__).parent.parent / "data"


def normalize(text: str) -> str:
    """去空白逐字比对口径：删除全部空白（含全角空格）后比较。"""
    return "".join(text.split())


def load_fragments(path: Path | None = None) -> Dict[str, Dict[str, Any]]:
    path = path or DATA_DIR / "fragments.sample.jsonl"
    fragments: Dict[str, Dict[str, Any]] = {}
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                rec = json.loads(line)
                fragments[rec["id"]] = rec
    return fragments


def check_question(q: Dict[str, Any], fragments: Dict[str, Dict[str, Any]]) -> List[Dict[str, Any]]:
    """返回该题的引用违规列表；空列表 = 引用全部落地。"""
    violations: List[Dict[str, Any]] = []
    for cit in q.get("citations", []):
        fid = cit.get("fragment_id", "")
        frag = fragments.get(fid)
        if frag is None:
            violations.append({"qid": q["qid"], "fragment_id": fid, "reason": "fragment_not_found"})
            continue
        quote = normalize(cit.get("quote", ""))
        if not quote:
            violations.append({"qid": q["qid"], "fragment_id": fid, "reason": "empty_quote"})
        elif quote not in normalize(frag["text"]):
            violations.append({"qid": q["qid"], "fragment_id": fid, "reason": "quote_not_in_fragment"})
    if not q.get("citations"):
        violations.append({"qid": q["qid"], "fragment_id": None, "reason": "no_citation"})
    return violations


def check_batch(
    questions: List[Dict[str, Any]], fragments: Dict[str, Dict[str, Any]]
) -> List[Dict[str, Any]]:
    """对一批题目做引用比对，返回违规明细（含引用落地率统计所需的全部信息）。"""
    violations: List[Dict[str, Any]] = []
    for q in questions:
        violations.extend(check_question(q, fragments))
    return violations


def grounding_rate(
    questions: List[Dict[str, Any]], fragments: Dict[str, Dict[str, Any]]
) -> Dict[str, int]:
    """引用落地率：命中讲义原文的引用数 / 全部引用数（136/136 那个口径）。"""
    total = grounded = 0
    for q in questions:
        for cit in q.get("citations", []):
            total += 1
            frag = fragments.get(cit.get("fragment_id", ""))
            if frag and normalize(cit.get("quote", "")) in normalize(frag["text"]):
                grounded += 1
    return {"grounded": grounded, "total": total}
