# Stage 6: Demo video

Goal: a video under the limit that shows the real product solving a real problem, so a judge who watches only this still understands and believes it. Load both the `demo-video` and `demo-recorder` skills (`skill` tool).

Judges often watch the video first and sometimes only the video. Mostly real footage, a clear story, no padding.

## Do

1. Act as director first: run the live build, inspect the core source, and write `demo/storyboard.md` from the template. Rules the gate enforces: timed rows, under the limit, at least 50% `live` footage, no long opening title card. Do not force a rigid fixed template that strips narrative framing or architectural clarity.
   Story shape (3-act order): Act 1 — concrete human problem opened with a real web-fetched licensed photo (`/home/yap/tools/demo-recorder/kit/fetch-photo.py` + `attribution.json`, 6-12s); Act 2 — **middle** tech stack & truthful architecture diagram separating build, runtime boundary, and storage from actual source (10-16s, zero invented backend); Act 3 — hybrid-studio live walkthrough (`<CameraStage>` wide context + `1.1x-1.35x` click push-ins / dense-UI expansion, undo/reload proof, `>= 50%` live) and URL payoff.
2. Every claim spoken in the narration must be in `project/claims.md`. No numbers you cannot prove. Brand palette in `<ThemeRoot>` must match the product's `design/tokens.css`.
3. Capture real browser footage with `/home/yap/tools/demo-recorder/record-demo.js` (CommonJS `demo/scenes.cjs`, shared `session` across stateful shots):
   - `node /home/yap/tools/demo-recorder/record-demo.js demo/scenes.cjs --check`
   - `node /home/yap/tools/demo-recorder/record-demo.js demo/scenes.cjs --dry --out demo/capture`
   Inspect `demo/capture/timestamps.json` and confirm every expected shot has a real `.webm` and no `error` field even if the CLI exits 0. (Fall back to `node scripts/browser/record.mjs demo/walkthrough.json --out demo/raw` only if `/home/yap/tools/demo-recorder` is unavailable on another host.)
4. Do not submit `demo-recorder`'s built-in `--out=demo.mp4` direct export as the final hackathon deliverable (its post phase pads captures with frozen tail frames and overlays ASS captions over bottom controls). Prepare audio/clips with `/home/yap/tools/demo-recorder/kit/tts-prep.py` + `retime-clips.mjs` (trimmed trailing TTS silence, `0.5-0.9s` between beats, pure `voice-only.m4a`, bottom-safe `.srt` cues) and assemble the final `submission/assets/demo.mp4` (1920x1080, H.264, AAC) in Remotion using `/home/yap/tools/demo-recorder/kit/remotion/` primitives (reusing `/home/yap/Test/photo-tells-remotion/node_modules` if present locally).
5. If the rules require showing a sponsor tool, include a short `live` segment of it working (specs, hooks, agent output, whatever the rules name) with the repo path visible.
6. Verify the finished `submission/assets/demo.mp4` with `/home/yap/tools/demo-recorder/kit/verify-demo.mjs` (`ffprobe`, decode, pure-voice `silencedetect -42dB d=0.8`, 8 keyframes + `contact.jpg`) and visually inspect the opening photo, middle architecture diagram, click zoom before/after, and final result before running `python3 scripts/gate.py 6`.

## Gate
`python3 scripts/gate.py 6`. Then the human watches it with sound and sets `human_approved_demo: yes`.

## Stop if
The product cannot be recorded doing its core flow. Go back to stage 4; do not paper over it with slides.
