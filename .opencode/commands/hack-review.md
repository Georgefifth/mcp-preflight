---
description: Independent evaluation in a fresh context. Usage: /hack-review slice | sprint-NN | final | contract <name> | competitor-ux <baseline|retest> <builder-model>
agent: evaluator
subagent: true
---

Evaluate: $ARGUMENTS

Follow your procedure for this target. For `competitor-ux`, use the local slice and write benchmark evidence as specified in that procedure. For other targets, use the next free round number by listing `evaluation/` first. The live URL is in `project/config.json`. Write the report, update `evaluation/bugs.md`, and reply with the verdict, scores and the single most important fix.
