# Demo Verification Notes (attempt 1/2)

L1 passed with warnings to review during L2 contact-24 inspection.

## Checks
- [PASS] `streams_and_resolution`: observed="1920x1080, dur=68.7s" (expected: video+audio, width>=1280, dur>1s)
- [PASS] `decode_clean`: observed="clean" (expected: 0 decode errors)
- [PASS] `voice_silence_gap`: observed="1.055s (6 gaps)" (expected: PASS<=1.5s, hard FAIL>3.0s)
- [PASS] `loudness_lufs`: observed="-16.5 LUFS, peak -1.36 dBTP" (expected: target -16 +-2.5 LUFS, peak <=0 dBTP)
- [PASS] `product_first_entry`: observed="8.57s" (expected: <= 45.0s before live UI)
- [PASS] `live_product_ratio`: observed="58.4%" (expected: >= 50% target (FAIL < 42%))
- [WARN] `narration_wpm`: observed="117.6 WPM" (expected: target 135-175 WPM (FAIL <115 or >195))
- [PASS] `spotlight_bounds`: observed="all in bounds" (expected: all rects within [0..100]%)
- [PASS] `srt_sidecar`: observed="17 cues" (expected: >= 1 subtitle cue)

Inspect 24-frame contact sheet: `/home/yap/Hack/agent-stack-48/evidence/demo-verify/contact-24.jpg`
