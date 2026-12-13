---
name: idea-cross-check
description: Independently challenge hackathon demand, alternatives, track fit and feasibility before a human picks a topic.
---

Review in a fresh OpenCode session on a model that did not generate the candidate evidence. Give it the same candidate evidence, official rule sources and time budget. Omit the author's proposed winner and previous reasoning. Let the reviewer search public sources independently, using its own queries.

For each idea, verify that the first-hand source describes the same user and occasion. Look for a stronger alternative, the reason to keep the existing workflow, any missed sponsor requirement and dependencies that break the schedule. Play through the first-use sequence from the evidence and name the exact moment of value. Judge whether the user would plausibly switch and whether the proposed moment actually follows from the experience. Treat editorials and predicted reactions as hypotheses. Cite URLs and observations.

### Calibration: do not mistake prior art for automatic rejection

Real, high-frequency problems almost always have existing scripts or adjacent-ecosystem tools. Do **not** push builders toward obscure niches judges will not care about.
- **When `- Verdict: contradicted` applies**: (1) the user pain/incidents cannot be verified; (2) a mainstream free tool the target user *already uses* on that exact occasion solves the workflow with equal or lower friction, OR the proposal is merely a generic thin LLM chat/summary wrapper; or (3) dependencies/schedule make a live end-to-end slice unbuildable.
- **When NOT to mark `contradicted`**: do not fail an idea solely because a similar mechanism exists in a *different* language or ecosystem (for example, NuGet/pub.dev vs Docker Compose), or because a niche/heavyweight CLI or self-hosted repo exists that users skip due to install/setup/account friction. If the pain and 10-second payoff hold and only the dossier's "first-ever / unclaimed" phrasing is overstated, mark `supported` (or `needs validation`) and explicitly state how to rewrite the positioning honestly.
- **What to absorb & what to beat**: for every assessed candidate, name 1–2 proven mechanisms/trust cues from the top existing solutions worth absorbing into the build (e.g., verbatim source quotes, disputed-claim flags, pinned-version matching, reversible plans) alongside the concrete friction gap (zero-install instant demo, clearer evidence, narrower sharper workflow) where this build wins.

Write `evaluation/idea-cross-check.md`. Give each independently assessed candidate a `## Idea A` section (use the supplied ID) and a `- Verdict: supported`, `- Verdict: needs validation`, or `- Verdict: contradicted` field. Include a source, the strongest counterevidence, what to absorb/beat from prior art, and what would change the verdict. If none advances, include a `## Search and rejections` section with public links and the most promising remaining lead or why searching further has low value. Record the model and time budget. The human makes the final choice.
