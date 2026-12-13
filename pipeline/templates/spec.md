# Spec: {{product}}

## Users and stories
For each story: who, what, why, and an acceptance line the evaluator can check.
- As {{user}}, I {{do something}} so that {{outcome}}. Accepted when {{observable result}}.

## Core flow
{{numbered steps from landing to the useful result, matching project/brief.md}}

## Product value
- Current workflow: {{what the target user does today, backed by research, and how to repeat it for comparison}}
- Representative case: {{a sourced or independently prepared case outside the bundled demo, including the user's starting input when the task requires it}}
- Required capabilities: {{what the smallest slice must let the user do to complete that case}}
- Observable payoff: {{what changes for the user and what observation would falsify the claimed improvement}}
- Next use or one-off payoff: {{how the user reuses the result in a follow-on task, or what delivers the entire payoff in one session}}

## Architecture
Smallest stack that works, with a reason for each piece. Mark each piece: runs in the browser / our server / third party.
- {{piece}}: {{why}}

## Judge-runnability
- Public URL, no login: {{how}}
- Local run: {{3 commands}}
- External services, their quotas and the fallback if they fail: {{...}}

## Data
{{what is stored, where, what is computed, what is example data and how it is labelled}}

## Risks
| Risk | Likelihood | Mitigation | Cut line |
|---|---|---|---|
| {{...}} | {{...}} | {{...}} | {{what we drop if it bites}} |

## Sponsor tool plan
{{or "none"}}

## Out of scope
{{copy from brief.md}}
