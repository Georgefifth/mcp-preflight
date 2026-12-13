---
name: product-taste
description: Turn an observed user problem into original product experiences and judge whether any is worth trying.
---

Start with a real scene from `customer-demand`. Ask who was doing what, what they actually tried, what they lost, and what would happen if they kept using their current workaround. Industry size, access to an API, and an existing product category do not establish this scene.

Explore distinct ways to change that same scene. Try removing a whole step, moving help to the moment of need, reversing who does the work, or making an outcome possible that the user currently settles without. Consider leaving the workflow as it is or using the strongest existing alternative. Keep the ideas exploratory until their value is clear. Apply the implementation budget after identifying the promising experiences.

For each survivor, write the smallest first-use sequence with a concrete input, action and visible result. Pinpoint the moment that might make someone curious, relieved, surprised, or willing to use it again. Explain why that specific person would switch on that specific occasion. A clearer sentence, fashionable styling or an AI-powered summary cannot supply a missing payoff. Record whether the payoff is observed or a hypothesis.

Use relevant product examples from the user's taste notes when available. Identify the exact experience worth learning from. Check crowding before recommending with `python3 scripts/devpost_search.py "<plain-words description>"` plus GitHub/Product Hunt search.

**Learn from prior art — do not chase obscurity.** Finding existing open-source tools or solutions in another ecosystem confirms real demand; never abandon a resonant problem just to chase an obscure niche where judges cannot feel the pain. For the top 2–3 real alternatives, explicitly answer:
1. **Absorb**: which proven mechanics, edge-case safeguards, or trust cues from their docs/design should you adopt and improve in your own architecture (citing inspiration openly in README/claims)?
2. **Beat**: what concrete friction (install/CLI overhead, login/config walls, wrong ecosystem, bloated platform UI, unverified summaries without source quotes) leaves target users stuck on that occasion?
3. **Honest positioning**: explain the sharper 10-second experience and better workflow fit rather than claiming "nobody has built this."

Avoid weak shapes: vague "platforms/hubs/OS", unasked metric dashboards, generic chat wrappers around an LLM, stitched multi-app Frankensteins, or anything requiring the judge's own data/API key/login to show value. The human can reject the whole shortlist. If no candidate gets past the current alternative and has a credible try-it moment, return no recommendation with evidence.

Methods adapted from [GStack office-hours](https://github.com/garrytan/gstack/blob/main/office-hours/SKILL.md), [Addy Osmani idea-refine](https://github.com/addyosmani/agent-skills/blob/main/skills/idea-refine/SKILL.md), and [RefoundAI product-taste](https://github.com/RefoundAI/lenny-skills/blob/main/skills/product-taste/SKILL.md).
