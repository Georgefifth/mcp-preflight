# Stage 3: Vertical slice

Goal: one core flow, working end to end with real logic, deployed at a public URL, looking the way the design direction says. This is the cheapest moment to find out the idea or the look is wrong. Nothing outside the slice contract gets built until a human approves.

## Do

Before starting implementation, rerun `python3 scripts/gate.py 2`. If it fails, return to Stage 2. For OpenCode projects configured with `slice_candidates: 2`, run `pipeline/variants/slice-comparison.md` first and continue below with the selected implementation. Projects with one candidate use the same hard checks and specialist QA without an A/B vote. Older configs without a `review_profile` can use the existing evaluator path.

1. Initialise the repo, commit, and push (private is fine until stage 7). Add a `LICENSE` now. Add every folder the rules require (see `config.required_paths`) and make sure `.gitignore` does not exclude them.
2. Build only what `contracts/slice.md` lists:
   - For a web UI, use the `modern-web-guidance` skill when making relevant browser implementation decisions. If missing, set it up as described in the slice comparison guide before building.
   - The core logic is real. Mocking is allowed only for the labelled example the instant demo path loads.
   - The first screen shows what the product does in plain words and one primary action. Apply `design/direction.md` and `design/ux-contract.md`, including the glossary and the states. If `design/tokens.css` exists, import and wire UI styles and component primitives (`var(--...)`) directly to it rather than writing ad-hoc colors or card boilerplate.
   - No tabs or panels that explain the product to the viewer. Explanations belong in the video and README.
   - No simulated telemetry, fake status lines, or fake scores. If a number is shown, it is computed.
3. Check the local slice and repair failures before publishing:
   - Run `python3 scripts/precheck.py --root . --url <local_url> --explore` (runs `code_lint.py`, `ui_lint.py`, `quality_commands`, `build`, `test`, and bounded UI state exploration). Fix any failure before spending specialist or vision review calls.
   - Run `node scripts/browser/probe.mjs <local_url> --out evidence/probe` and run up to 3 visual-diff refinement rounds: `python3 scripts/visual_refine.py critique --root . --desktop evidence/probe/desktop-fold.png --mobile evidence/probe/mobile-fold.png [--ref design/references/mobbin-primary.png] --out evidence/visual-refine/round-NN.json`. If it exits 1, fix structural layout or UX flaws (not just button borders) per `evidence/visual-refine/round-NN.md` and re-run `precheck.py` + `probe.mjs` until exit 0 or 3 rounds complete. Keep each refinement pass focused on the UI files + `design/tokens.css` + `round-NN.md` (text-only Flash models with 8K output limits can hit reasoning truncation if asked to read 10+ files at once), or run UI implementation/refinement on a vision-capable model (`vultr/glm-5.3` or `vultr/mimo-v2.6-pro`).
   - Run the reviewed product-use case using a representative instance outside the bundled demo. Record the input or provenance, exact steps, observed result, comparison with the current workflow, and whether the promised benefit was demonstrated. A reproducible flow without the promised usable result requires repair or a narrower specification and fresh review.
   - If the configured review profile has one candidate, run the shared browser task and independent functional and visual specialist reviews as in steps 3–5 of `pipeline/variants/slice-comparison.md`, keeping one candidate in the manifest.
   - With the Vultr review profile, run `pipeline/variants/competitor-ux-benchmark.md` on the selected local slice. Complete the baseline and retest before publishing. Keep the bench scores separate from candidate selection.
4. Deploy to a real **free-tier public URL** (pre-authorized using authenticated host CLIs: `NO_UPDATE_NOTIFIER=1 vercel --prod --yes </dev/null`, `render`, or `github.io` via `gh` — never leave `live_url` on `localhost` when a deploy CLI is available). Put the `https://` URL in `project/config.json` as `live_url`, verify `/api/health` or landing HTTP 200, and run `node scripts/browser/probe.mjs <live_url> --out evidence/probe`.
5. Run `/hack-review slice`. The evaluator works in a fresh context, tests the live URL, runs the stranger test, and writes `evaluation/slice-round-N.md`. Fix every P0/P1 and any score below its threshold, then run it again. Maximum 3 rounds. When a round passes, tick the boxes in `contracts/slice.md` that the report shows as passing. If a criterion still fails after 3, stop and tell the human which one and what you would cut.
6. Write `evidence/slice/notes.md`: five screenshots (desktop and mobile), what is real, what is stubbed, what you would change, and 3 honest weaknesses.
7. Run the gate, then stop and ask the human to open the URL themselves.

## Gate
`python3 scripts/gate.py 3`. Needs the live URL, a clean probe, a clean lint, a passing evaluation, then the human's approval.

## Stop if
The human has not approved the slice. Do not start stage 4. If they reject it, write down exactly what they disliked in `STATE.md` and revise the direction, not just the code.
