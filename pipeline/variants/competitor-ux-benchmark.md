# Hands-on competitor UX benchmark

Run this on the selected local slice before public deployment when the review profile is Vultr. Use `browser-verification` for browser evidence. The browser-capable evaluator plays the task, the vision reviewer applies the same score anchors to the captures, and the builder implements any fixes.

Start the selected local slice and record its URL as `local_url` in `project/config.json`. Call `/hack-review competitor-ux baseline <builder-model>`, then implement the supported fixes and call `/hack-review competitor-ux retest <builder-model>` against the revised build. The builder saves the reusable lesson after the retest.

1. **Choose one task.** Start from the approved representative case in the spec. Pick the closest accessible alternative from the idea research. Try the next relevant alternative if access prevents a useful comparison. Choose one relevant viewport. Record equivalent starting inputs, the expected useful outcome, and any difference in starting conditions.
2. **Use the actual products.** In clean browser sessions, click or enter the input, complete the task, and inspect the result. Include a public browser version of the competitor or an authorized browser-accessible demo. Save a trace per product under `evidence/ux-benchmark/` with the URL, access date, exact actions, action count and observed outcomes or failure. Save real first-screen and outcome PNGs at the same viewport, using scale 1 and without full-page capture. A screenshot of the visible failure state can be an outcome for an attempted task. A listing, marketing page, sign-in wall or unavailable app has access `blocked`. Log that attempt and reason, provide no score, and preserve the limitation. Restrict the evidence sent to the vision model to public or approved test material.
3. **Score the baseline.** Use `pipeline/templates/ux-benchmark.json` as `evidence/ux-benchmark/baseline-manifest.json` and run the command below. Record the actual builder model. The script sends PNGs and observed traces to a fresh image-capable Vultr reviewer. Compare scores by dimension using the cited observations. The benchmark uses these scores to locate specific improvements. Candidate selection still uses the separate blind review.

   ```bash
   python3 scripts/benchmark_ux.py review evidence/ux-benchmark/baseline-manifest.json --out evidence/ux-benchmark/baseline.json
   ```

4. **Fix and retest.** Choose a small number of changes that improve the user task and fit the approved scope. Record what changed and why. If the gap changes the core promise, revise the specification and have it reviewed again. Run the exact task on the revised build and recapture our implementation. Keep the same competitor traces and captures. Copy the baseline manifest to `retest-manifest.json`, update our trace and PNGs, and run the same command with `--out evidence/ux-benchmark/retest.json`. If you supplied `--model` for the baseline, supply the same model for the retest. Explain improvements using observable changes in the screenshots or interaction traces. Record regressions and inconclusive results too. If there is no supported change, record why and preserve the repeated result. Rerun affected slice checks after changes.
5. **Keep the lesson.** Record the concrete change and the lesson the retest supports. Keep project evidence in the original folder. The shared local history holds the task, observation-based scores, change and lesson. It defaults to `../.hackathon-ux-history`. Set `HACKATHON_UX_HISTORY` to the same absolute directory when projects are in different locations.

   ```bash
   python3 scripts/benchmark_ux.py remember evidence/ux-benchmark/baseline.json evidence/ux-benchmark/retest.json --change "What changed or why the UI was retained" --lesson "Observed result and when the lesson applies"
   ```
