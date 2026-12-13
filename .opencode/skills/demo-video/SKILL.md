---
name: demo-video
description: Plan, record and check a hackathon demo video built from real product footage using demo-recorder v2. Use in stage 6.
---

## What judges say

Devpost's own guidance and its judges agree on the shape: hook them with a concrete problem in seconds, jump straight into the working product before they tune out, prove how it works and what you measured, and never make anyone read walls of slide text. Most hackathons cap videos at 3 minutes. See `docs/WHY.md`.

## Default Shape: Product-First Championship Flow (aim for 1:20 to 2:20 when cap is 3:00)

| Time | Content | Type |
|---|---|---|
| 0–18s | **Domain-native visual hook** (`CardFlipStamp`, `DotMatrixScale`, `AlertWallQuiz`, or `WaveformStat`; `PhotoOpening` only if real photo beats data visual). No generic title/logo card. | slide |
| 18–75s | **Live product FIRST (`<= 45s` entry, `>= 50%` runtime)**: edge-to-edge `<FullBleedStage>` desktop UI (or `<MobileSplitStage>` for portrait mobile only) with zoom keyframes, light `<CornerPill>` notes, `fastForward` (`4x–8x`) over slow waits, and reload/persistence proof. | live |
| 75–100s | **How It Works & Real Code** (`<CodePipelineSync>` or `<LiveDataFlow>` backed strictly by actual repo code). | slide |
| 100–120s | **Engineering Proof** (`<BenchmarkBars>` comparing measured baselines/fixtures from `project/claims.md` + scope boundaries). | slide |
| 120–130s | **Callback Closing** (`<CallbackClosing>` echoing opening delta + Live URL + GitHub Repo side by side). | slide |

*(Legacy `preset: editorial-classic` places architecture before live UI only if `demo/storyboard.md` explicitly declares it.)*

## Writing the narration (135–175 WPM)

- One idea per sentence. Present tense. "Here I paste a compose file. Stackcheck flags the undocumented VA-API regression."
- State user + concrete pain in the opening sentence.
- Zero unbacked numbers — every number must exist in `project/claims.md`.
- Zero superlatives. Let the benchmark and live workflow prove quality.

## Recording and Assembly (`demo-recorder` v2 Director Kit)

Load the global `demo-recorder` skill alongside this skill:

1. **Plan as director first**: write `demo/storyboard.md` (`>= 5` timed rows, first `live` row starts `<= 45s`, `>= 50%` `live` footage). Choose the domain-matching hook/proof primitives from `demo-recorder/kit/SKILL.md`.
2. **Capture raw browser clips (`demo-recorder --dry`)**: write `demo/scenes.cjs` using shared `session`, `waitFor`, `{ type: "fastForward", speed: 5, actions: [...] }` around slow fetches, and `{ type: "measure", id, sel, padPx }` for any optional spotlight rect:
   - `node /home/yap/tools/demo-recorder/record-demo.js demo/scenes.cjs --check`
   - `node /home/yap/tools/demo-recorder/record-demo.js demo/scenes.cjs --dry --out demo/capture`
   - Confirm `demo/capture/detected-theme.json` was extracted and every shot in `demo/capture/timestamps.json` has a valid `.webm` and no `error`.
3. **Assemble in Remotion with `demo-recorder` v2 kit**:
   - Copy `/home/yap/tools/demo-recorder/kit/remotion` to `src/kit` and resolve `<ThemeRoot theme={resolveTheme(detectedTheme)}>` cleanly.
   - Run `python3 /home/yap/tools/demo-recorder/kit/tts-prep.py --beats demo/beats.json --out-dir public/audio` (routes `vultr -> alibaba -> edge-tts` with SHA-256 cache; if `--on-exhausted pause` returns **exit 42**, STOP immediately and surface `public/audio/provider-errors.json` so keys can be rotated).
   - Run `node /home/yap/tools/demo-recorder/kit/retime-clips.mjs --beats demo/beats.prepared.json --out-timeline timeline.json --public-dir public --timestamps demo/capture/timestamps.json --head-pad 0.18 --tail-pad 0.55 --act-gap 0.70 --overlap-frames 8 --bgm editorial` (emits speed-ramped clips, ducked BGM mix `-16 LUFS`, and `captions.en.srt`).
   - Use `<CaptionBar mode="slim-bottom" />` (or `"off"` with external `.srt`) and `<SceneTransition>` between beats.
   - Render `submission/assets/demo.mp4` (`1920x1080`, `h264`, `aac`).

## Capped L1 + L2 Verification (Max 2 Repair Rounds Total)

- Run L1 gate:
  `node /home/yap/tools/demo-recorder/kit/verify-demo.mjs --video submission/assets/demo.mp4 --out-dir evidence/demo-verify --voice-only public/audio/voice-only.m4a --timeline timeline.json --srt captions.en.srt --attempt 1 --max-attempts 2`
- **Token budget guard:** For L2 visual inspection, inspect **ONLY 1 image** (`evidence/demo-verify/contact-24.jpg`) plus **at most 2** zoom frames (`evidence/demo-verify/frames/f*.png`).
- Repair at most once (`--attempt 2`). If `--attempt 2` still fails (`exhaustedRetries: true`), **STOP looping**, keep `evidence/demo-verify/demo-errors.json` + `evidence/demo-verify/review-warnings.md`, and escalate cleanly.
- Run `python3 scripts/gate.py 6` (checks storyboard timing, live ratio, mp4 metadata, and `evidence/demo-verify/verification.json` if present).

## Avoid

- Permanent desktop browser chrome + 35% static `StepRail` squeezing the live app.
- Slapping heavy black-scrim red `SpotlightCallout` boxes across every beat.
- Looping LLM/TTS calls on exhausted credits (`401/402/403/429`) or beyond 2 QC attempts.
