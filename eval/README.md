# 出题检查 · 一道单选题为什么会让整批回退

[返回培训平台](../README.md#一道题从哪里来) · [查看两批样例](data/gen_outputs.sample.json) · [查看输出结构](schemas/gen_output.schema.json)

一份草稿需要按指定题型组卷。局部删去坏题以后，一批题可能已经缺了整类题型。这个例子演示如何先检查单题，再判断整批草稿能否交给审核人。

## 直接运行

在仓库根目录用 Python 3.8+ 执行，仅依赖标准库。

```bash
python eval/run_gates.py
```

脚本读取[合成讲义](data/fragments.sample.jsonl)和两批固定输出，生成 `eval/report.json`，无需连接模型。示例里的请求量和成本字段仅用于演示统计方法。

| 批次 | 观察到的结果 | 批次决定 |
| --- | --- | --- |
| `B-001` | 5 道题全部通过，题型配比符合要求 | `degraded: false`，送人工审核 |
| `B-002` | 4 道题仅 1 道通过单题检查，缺少单选和多选 | `degraded: true`，整批回退，不能只用剩下的题交付 |

## 按报告复查

| 检查 | 对照样例 |
| --- | --- |
| [题目结构](gates/structure_gate.py) | Q6 的单选题有两个正确答案，Q7 的多选题只有一个正确答案 |
| [引用原文](gates/citation_gate.py) | Q7 引文在对应片段中找不到，去空白后仍无法逐字匹配 |
| [风险规则](gates/compliance_gate.py) | Q8 命中禁忌词。低置信度单独标记 `aiReviewFlag`，供人工复核 |
| [批次配比](gates/ratio_gate.py) | 对照请求规格统计可用题型。硬性检查失败时不混拼不同来源的批次 |

完整判定过程见 [run_gates.py](run_gates.py)。以上使用构造数据，实际出题仍需教师审核。需要了解人工操作如何追溯，可继续运行[审计示例](../audit/README.md)。
