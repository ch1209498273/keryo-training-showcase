#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""哈希链审计 · 脱敏参考实现。

对应生产设计原则："管理员操作写追加式日志并做链校验，写审计失败就拒绝这个操作。"

- 追加式（append-only）：新条目挂在链尾，永不改写历史条目；
- 每条 entry_hash 覆盖 seq / 时间 / 操作人 / 动作码 / payload 摘要 / 前驱哈希——
  改任何一处（包括 payload 本身）都会让后续整条链校验失败；
- 校验器逐条重算，返回第一处断裂位置，便于定位篡改点。

零依赖，Python 3.8+。

用法：
    python hash_chain.py            # 跑内置演示：追加 3 条 → 校验通过 → 篡改 1 条 → 校验断裂
    python hash_chain.py --gen      # 重新生成 audit_log.sample.jsonl（内容确定性）
"""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

GENESIS_PREV = "0" * 64
SAMPLE_PATH = Path(__file__).parent / "audit_log.sample.jsonl"


def _canonical(obj: Any) -> str:
    """规范化序列化：键排序、去歧义空白，保证跨环境哈希一致。"""
    return json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def _sha256(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def payload_hash(payload: Dict[str, Any]) -> str:
    return _sha256(_canonical(payload))


def make_entry(seq: int, ts: str, actor: str, action: str, payload: Dict[str, Any], prev_hash: str) -> Dict[str, Any]:
    ph = payload_hash(payload)
    entry_hash = _sha256(_canonical({
        "seq": seq, "ts": ts, "actor": actor, "action": action,
        "payload_hash": ph, "prev_hash": prev_hash,
    }))
    return {
        "seq": seq, "ts": ts, "actor": actor, "action": action,
        "payload": payload, "payload_hash": ph,
        "prev_hash": prev_hash, "entry_hash": entry_hash,
    }


def append(chain: List[Dict[str, Any]], ts: str, actor: str, action: str, payload: Dict[str, Any]) -> Dict[str, Any]:
    """追加一条审计记录。生产语义：写审计失败 → 本次业务操作整体拒绝（fail-closed）。"""
    seq = chain[-1]["seq"] + 1 if chain else 1
    prev = chain[-1]["entry_hash"] if chain else GENESIS_PREV
    entry = make_entry(seq, ts, actor, action, payload, prev)
    chain.append(entry)
    return entry


def verify(chain: List[Dict[str, Any]]) -> Tuple[bool, Optional[int], Optional[str]]:
    """逐条重算哈希。返回 (是否完好, 第一处断裂的 seq, 断裂原因)。"""
    prev = GENESIS_PREV
    for entry in chain:
        if entry["seq"] != (1 if prev == GENESIS_PREV else None) and entry.get("prev_hash") != prev:
            return False, entry["seq"], "prev_hash_mismatch（链条断裂或条目被删除）"
        ph = payload_hash(entry["payload"])
        if ph != entry["payload_hash"]:
            return False, entry["seq"], "payload_hash_mismatch（payload 被篡改）"
        expect = _sha256(_canonical({
            "seq": entry["seq"], "ts": entry["ts"], "actor": entry["actor"],
            "action": entry["action"], "payload_hash": entry["payload_hash"],
            "prev_hash": entry["prev_hash"],
        }))
        if expect != entry["entry_hash"]:
            return False, entry["seq"], "entry_hash_mismatch（条目字段被篡改）"
        prev = entry["entry_hash"]
    return True, None, None


def build_sample_chain() -> List[Dict[str, Any]]:
    """确定性样例链：改分留痕 → 权限变更 → 报告导出。actor/对象均为合成演示数据。"""
    chain: List[Dict[str, Any]] = []
    append(chain, "2026-11-02T09:12:05+08:00", "demo:nurse-leader", "SCORE_OVERRIDE",
           {"exam_id": "demo:EX-2081", "student": "demo:S-114", "before": 72, "after": 85,
            "reason_code": "JUDGE_BASIS_ERROR", "approver": "demo:trainer-admin"})
    append(chain, "2026-11-02T09:30:00+08:00", "demo:sys-admin", "PERMISSION_CHANGE",
           {"role": "demo:center-manager", "menu": "demo:exam-audit", "effect": "grant"})
    append(chain, "2026-11-03T18:05:40+08:00", "demo:trainer-admin", "EXPORT_REPORT",
           {"report": "demo:quarterly-training", "rows": 2414, "scope": "demo:center-A"})
    return chain


def _dump(chain: List[Dict[str, Any]], path: Path) -> None:
    with open(path, "w", encoding="utf-8") as f:
        for entry in chain:
            f.write(json.dumps(entry, ensure_ascii=False) + "\n")


def _demo() -> None:
    chain = build_sample_chain()
    ok, seq, reason = verify(chain)
    print(f"追加 {len(chain)} 条后校验: {'✓ 链完好' if ok else f'✗ 断裂@{seq}: {reason}'}")

    # 模拟篡改：有人把 72 分改成 92 分再落库
    chain[0]["payload"]["before"] = 92
    ok, seq, reason = verify(chain)
    print(f"篡改第 1 条 payload 后校验: {'✓ 链完好' if ok else f'✗ 断裂@{seq}: {reason}'}")

    # 模拟删记录：直接抹掉中间一条
    chain2 = build_sample_chain()
    del chain2[1]
    ok, seq, reason = verify(chain2)
    print(f"删除第 2 条后校验: {'✓ 链完好' if ok else f'✗ 断裂@{seq}: {reason}'}")


if __name__ == "__main__":
    if "--gen" in sys.argv:
        chain = build_sample_chain()
        _dump(chain, SAMPLE_PATH)
        print(f"已生成 {SAMPLE_PATH.name}（{len(chain)} 条，确定性内容）")
        sys.exit(0)
    _demo()
