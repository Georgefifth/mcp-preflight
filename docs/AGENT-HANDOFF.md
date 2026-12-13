# Hackathon Pipeline collaboration handoff

Updated 2026-12-01 (Asia/Kuala_Lumpur). The Creators AI Winter Challenge has ended. Untouched is a completed trial for diagnosing the pipeline. The next task is to review the pipeline and incorporate the user's upcoming ideas.

## Objective and roles

Build a reusable pipeline that turns a hackathon brief into a small, useful product, a credible demo, and a submission package. The user expects OpenCode to keep moving between decision points. The pipeline should catch weak product scope, missing evidence, and rough execution early enough to fix them.

- **User:** confirms eligibility, chooses the idea, approves the slice and demo, and handles public submission.
- **OpenCode builders:** do the project research, design, implementation, and revisions. Freeze the task, prompts, inputs, and budget when comparing lanes. Preserve initial outputs and failures.
- **Independent reviewers:** inspect the actual product and evidence. A documented, reproducible failure against a hard requirement can send a candidate back. With two qualified candidates, run randomized, anonymized A/B with swapped order for key decisions. A single qualified candidate receives specialist acceptance review.
- **Pipeline agents:** maintain the machinery, verify that its normal entry points honor the workflow, and audit evidence. During a product trial, leave implementation to OpenCode. Coordinate with each other using explicit ownership and an independent review before merging conclusions.

## Read first

| Location | Purpose |
| --- | --- |
| `/home/yap/Test/hackathon-pipeline-main` | Active pipeline source. See [the stage overview](../README.md), [the OpenCode goal](../pipeline/GOAL.txt), and [the gate script](../scripts/gate.py). |
| `/home/yap/Hack` | Old workflow. Read `Prompt 1.txt` for research and selection, `Prompt 2.txt` for hands-on competitor comparison and product revision, `Prompt 3.txt` for browser QA, `Prompt 3.5.txt` for independent real-world validation, and `Prompt 4.txt` for visual storytelling in the demo. |
| `/home/yap/Test/hackathon-formal-trial-2026-11-30` | Preserved trial root, logs, and `trial.json`. The selected project is in `creators-ai-winter-idea-round-3/`. |
| `/home/yap/Test/demo-recorder-opencode/photo-tells-opencode.mp4` | The user's preferred reference for demo pacing and storytelling. |

The main pipeline currently goes from intake and evidence-first idea selection to spec, slice, build-out, independent review, demo, and submission. `/goal` and `/hack-next` drive the stage files, and `scripts/gate.py` returns the stage verdict. Some trial orchestration, including launching isolated lanes and assembling evidence, was manual. An unattended run through the full workflow remains unverified.

## What Untouched showed

The product promise was to turn a traveller's used and unused items into a better list for the next trip. The slice deliberately shipped with a single worked example. Its contract excluded creating, pasting, or importing a personal list. The browser checks verified an example flow that a user could try but could not apply to their own packing.

Under the selected trial folder, read these together:

1. `project/ideas.md` and `evaluation/idea-cross-check.md`: researchers found first-hand public discussion and multiple commercial alternatives, mainly through store listings and public pages. The review corrected the claim about Android availability. It also recorded that competitors had not been used hands-on and that willingness to adopt the workflow repeatedly remained unverified. The suggested advantage was narrower than the product pitch.
2. `project/brief.md`, `project/spec.md`, `design/ux-contract.md`, and `contracts/slice.md`: verify where personal lists were removed and what the checks actually asserted.
3. `STATE.md`, `evidence/slice-comparison-results.md`, and `evidence/review/slice-attempt-01/result.json`: GLM Flash passed all 13 shared browser checks. DeepSeek Flash failed the double-click cut/reset case. Qwen and MiMo passed functional and visual specialist review on GLM. Only one candidate qualified, so there was no model A/B vote. MiMo reported that the mobile result gave reset too much prominence and still passed it under the criteria it received. The review snapshot contained two product screenshots and no reference image.
4. `evidence/deployment/result.json`, `evidence/deployment/qa/`, and `evidence/visual-revision-01/qa/`: the GLM build was deployed after user authorization. The user found it rough. The isolated OpenCode revision improved first-screen density and made reset quieter. It passed 13/13 locally and stayed on visual hold. The formal slice evaluation and the user's slice approval were still open when the trial stopped.

The key failure was at the handoff from research to spec. The review treated the ability to try the example as sufficient evidence to go ahead, then the contract removed a capability needed for the product promise. The operator allowed that scope and eventually recommended publication after functional and specialist passes. Keep browser correctness, representative product use, visual craft, and market adoption separate when assessing the evidence.

## What has changed in the active pipeline

- **Stage 2 product-value gate.** The spec records the current workflow, a representative case outside the bundled demo, necessary capabilities, observable payoff, and either follow-on use or a complete one-off payoff. A fresh evaluator must map the case to concrete contract checks and issue a product-value verdict. A digest ties the review to the current brief, spec, direction, UX contract, and slice contract. Stage 3 reruns Gate 2 before implementation, and the independent slice evaluation must record the observed representative outcome. In a local replay, the original Untouched artifacts passed the legacy Gate 2 and failed the updated one.
- **Visual acceptance before publication.** The specialist gets actual desktop and mobile first and result captures, visual expectations, and reference material. It evaluates what draws attention first, what fits before scrolling, and whether the right task or outcome leads. This applies even when the run has only one qualified candidate. See [the slice variant](../pipeline/variants/slice-comparison.md) and [review manifest](../pipeline/templates/slice-review.json).
- **Hands-on competitor UX benchmark.** With the Vultr profile, use the selected slice and an accessible competitor to perform the same task at the same viewport. Capture actual actions, outcome, and first/outcome PNGs. An independent vision model scores hierarchy, craft, feedback, and task friction on anchored 1–5 scales. A blocked competitor gets a documented limitation and no score. After a supported change, replay the same task with the same reviewer and fixed competitor captures. Gate 3 checks both reports. See [the benchmark procedure](../pipeline/variants/competitor-ux-benchmark.md) and [scorer](../scripts/benchmark_ux.py).
- **Cross-project learning.** Save the change, observed before/after results, and transferable lesson in the local shared UX history. Stage 2 reads it with `python3 scripts/benchmark_ux.py history`. The default is `../.hackathon-ux-history` relative to the project. Set `HACKATHON_UX_HISTORY` to a common absolute directory for projects in separate locations. Raw evidence stays in its original project folder. A Space or MCP integration remains an option.

The last benchmark checks were local tests with stubbed model replies. The new gate and benchmark have yet to be exercised together in a fresh paid OpenCode/Vultr run against a real competitor. The old Untouched folder preserves the earlier pipeline and evidence.

## Models, Skills, and pending workflow changes

- **Vultr profile:** see [vultr-review.json](../pipeline/profiles/vultr-review.json). Builders are DeepSeek 1017 Flash and GLM 5.3 Flash. Specialist pools also include Qwen 3.8 Flash Next and MiMo Flash. Vision benchmark defaults to a configured image-capable reviewer other than the builder, normally MiMo Flash. GLM 5.3 and MiMo Pro are escalation models for unsettled comparisons. Use the existing CLI/provider setup. Model availability and credits should be checked when a real run is requested.
- **Skills actually used:** OpenCode logs `idea-round-3-draft.jsonl` and `idea-round-3-review.jsonl` show the local `customer-demand`, `product-taste`, and `idea-cross-check` loaded in their respective sessions. The local `product-taste` adapts parts of Addy Osmani's `idea-refine`; the upstream `agent-skills` pack was not installed for the trial. `design-direction` and `customer-clarity` were loaded in the spec work. Both builders read Modern Web Guidance. GLM's `trials/slice-01/new-glm/NOTES.md` explains its use for accessibility and HTML semantics. There was no controlled run measuring MWG's effect.
- **Design flow under discussion:** add a cheap, single-idea prototype after user selection to prove the core task before spending on full UI implementations. The existing prototype variant compares different ideas. The user asked about design Skills. Our recommendation was to use a dedicated `frontend-design` Skill with real content and reference images for layout and hierarchy. It is still uninstalled. Preserve the stronger old `Prompt 2` and `Prompt 3.5` ideas, especially real competitor use, external cases, observable before/after comparisons, and keeping failed evidence.
- **Orchestration:** n8n is a possible future scheduler for launch, retry, approval, and resume. Current work relies on local stage scripts and OpenCode. The product judgment and evidence rules should remain reusable by any orchestrator.

## Demo handoff

The agreed target is AI-directed video creation. The director chooses shots, narration, photos, architecture diagrams, and edits. Scripts verify facts, clicks, input files, subtitles, and runtime. In unattended tests, freeze inputs and prompting, keep original outputs and failed evidence, and have the operator assess the result.

- Local baseline repo: `/home/yap/tools/demo-recorder` at parent commit `49f3968`. Latest local Skill: `/home/yap/.codex/skills/demo-recorder/SKILL.md`. Published selected portable work: `Georgefifth/demo-recorder`, branch `codex/local-demo-recorder`, commit `78d7f2c`. At publication, GitHub default `master` pointed to the older variant at `133b237`. The Beli spec had a narration-duration warning.
- From the Photo Tells reference, keep the concrete opening problem, direct English sentences, separation of build/run/storage in diagrams, UI context before a zoom, and cuts aligned to spoken ends.
- [Stage 6](../pipeline/stages/06-demo.md) still specifies Playwright capture and FFmpeg. Integrating the agreed local director/recorder workflow is pending. The earlier fixed-template automation trial is archived at `/home/yap/Test/pipeline-automation-trial/audit/acceptance.json` for comparison. Do not re-enable it for this handoff.

## Independent review request

1. Read the active prompt and script at each normal entry point. Check where the workflow is enforced and where it still relies on the model following prose. In particular, trace `/goal`, `/hack-next`, Gate 2, the selected-slice benchmark, and Gate 3.
2. Reconcile important claims with the original trial evidence. Focus on whether a fixed example could still pass as a representative case, whether unavailable competitors are visibly limited, and whether the retest proves an observable change.
3. From the pipeline root, run `PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s scripts -p 'test_*.py'`. The suite had 18 passing tests at the benchmark handoff. Use scratch copies for replays that write `evidence/gates/`.
4. Return findings in priority order with a file or evidence link, the smallest reproducing case, and a concrete fix. Mark speculation and questions separately. Have one agent own edits for each file and a different agent retest them. Wait for the user's new ideas before extending or rerunning the finished competition.
