#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""四道硬闸串联 runner · 脱敏参考实现。

判定逻辑与生产一致：
- 闸①②③④ 任何硬失败 → 整批 degraded=true，降级回退已有 workflow；
- 绝不拼盘：不把 Agent 的 2 题和 Workflow 的 3 题凑成一批对外；
- 通过的批次输出批次指标：引用落地率、单题调用次数、单题算力成本（按单价快照）。

零依赖，Python 3.8+，输出确定性。
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List

from gates import citation_gate, compliance_gate, ratio_gate, structure_gate

DATA_DIR = Path(__file__).parent / "data"

# 单价快照（¥ / 百万 token）——看板读快照而不是现价，改价不篡改历史成本
PRICE_SNAPSHOT = {"input_per_1m_cny": 2.0, "output_per_1m_cny": 8.0}


def _load_batches(path: Path) -> List[Dict[str, Any]]:
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def cost_per_question(usage: Dict[str, int], n_questions: int) -> float:
    cost = (
        usage["prompt_tokens"] * PRICE_SNAPSHOT["input_per_1m_cny"]
        + usage["completion_tokens"] * PRICE_SNAPSHOT["output_per_1m_cny"]
    ) / 1_000_000
    return cost / max(n_questions, 1)


def run_batch(batch: Dict[str, Any], fragments: Dict[str, Dict[str, Any]]) -> Dict[str, Any]:
    questions = batch["questions"]
    n = len(questions)

    # 闸① 结构
    structure_violations = structure_gate.check_batch(questions)

    # 闸② 引用逐字比对
    citation_violations = citation_gate.check_batch(questions, fragments)
    grounding = citation_gate.grounding_rate(questions, fragments)

    # 闸③ 合规（禁忌词硬失败 + 低置信软标记）
    compliance = compliance_gate.check_batch(questions)

    # 汇总硬失败的题目 → 配比只数活下来的题
    invalid_qids = set(structure_violations)
    invalid_qids |= {v["qid"] for v in citation_violations}
    invalid_qids |= {v["qid"] for v in compliance["violations"]}
    valid_qids = {q["qid"] for q in questions} - invalid_qids

    # 闸④ 题型配比
    ratio_violations = ratio_gate.check_batch(questions, batch["requested"], valid_qids)

    hard_fail = bool(structure_violations or citation_violations or compliance["violations"] or ratio_violations)

    usage = batch.get("usage", {"calls": 0, "prompt_tokens": 0, "completion_tokens": 0})
    result: Dict[str, Any] = {
        "batch_id": batch["batch_id"],
        "mode": batch.get("mode", "agent"),
        "requested": batch["requested"],
        "degraded": hard_fail,          # 整批降级：不拼盘
        "action": "fallback_to_workflow" if hard_fail else "publish_for_review",
        "gates": {
            "structure": {"violations": structure_violations},
            "citation": {"violations": citation_violations, "grounding_rate": grounding},
            "compliance": compliance,
            "ratio": {"violations": ratio_violations},
        },
        "metrics": {
            "questions": n,
            "valid_questions": len(valid_qids),
            "calls_per_question": round(usage.get("calls", 0) / max(n, 1), 2),
            "cost_per_question_cny": round(cost_per_question(usage, n), 5),
        },
    }
    return result


def main() -> None:
    fragments = citation_gate.load_fragments()
    batches = _load_batches(DATA_DIR / "gen_outputs.sample.json")

    report = [run_batch(b, fragments) for b in batches]

    print("=" * 64)
    print("出题 Agent 四道硬闸 · 参考实现演示（合成数据）")
    print("=" * 64)
    for r in report:
        print(f"\n批次 {r['batch_id']}（mode={r['mode']}，规格 {r['requested']}）")
        g = r["gates"]
        print(f"  闸① 结构   : {'通过' if not g['structure']['violations'] else g['structure']['violations']}")
        print(f"  闸② 引用   : 落地率 {g['citation']['grounding_rate']['grounded']}/{g['citation']['grounding_rate']['total']}",
              f"｜违规: {g['citation']['violations']}" if g["citation"]["violations"] else "")
        print(f"  闸③ 合规   : 硬失败 {len(g['compliance']['violations'])} ｜软标记(aiReviewFlag) {len(g['compliance']['soft_flags'])}")
        for v in g["compliance"]["violations"]:
            print(f"      └─ {v['qid']} 禁忌词命中: {v['taboo_hits']}")
        for f in g["compliance"]["soft_flags"]:
            print(f"      └─ {f['qid']} 低置信度({f['confidence']}) → 打软标记，交审核人判断")
        print(f"  闸④ 配比   : {'通过' if not g['ratio']['violations'] else g['ratio']['violations']}")
        print(f"  ⇒ degraded={r['degraded']}  action={r['action']}")
        print(f"     指标: 有效题 {r['metrics']['valid_questions']}/{r['metrics']['questions']} ｜ "
              f"单题调用 {r['metrics']['calls_per_question']} 次 ｜ 单题算力 ¥{r['metrics']['cost_per_question_cny']}")

    out = Path(__file__).parent / "report.json"
    out.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\n明细已写入 {out.name}")


if __name__ == "__main__":
    main()
