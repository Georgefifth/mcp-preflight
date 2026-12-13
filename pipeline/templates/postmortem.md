# Post-mortem {{NN}}: {{short title}}

- stage: {{n}}
- check that kept failing: {{gate check or contract line}}
- attempts: 3
- status: open

## What was tried
1. {{attempt, and what happened}}

## Best guess at the root cause
{{...}}

## What to try next (a different approach, not the same one again)
{{...}}

## Rule proposal (optional, if statically preventable)
- Draft a candidate rule under `evidence/rule-proposals/{{rule-id}}/` (`rule.yaml`, `bad.<ext>`, `good.<ext>`, `README.md`) and run `python3 scripts/promote_rule.py verify evidence/rule-proposals/{{rule-id}}` (never modify `rules/code/` or active gates directly).
