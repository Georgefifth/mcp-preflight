contract: slice
verdict: PASS
product use: PASS
scores: function=5 clarity=5 truth=5 design=4 originality=4 craft=5
p0: 0
p1: 0
builder_model: gemini-4-neon
evaluator_model: qodercli

# Slice evaluation — MCP Preflight (round 1)

Independent Stage 3 evaluator, fresh context. Graded against `contracts/slice.md` and `design/ux-contract.md` by driving the live build at `https://mcp-preflight.vercel.app` (HTTP 200) with my own Playwright/curl checks, plus inspection of the builder's captured evidence.

## Contract checks

| # | Contract behaviour | Result | How verified |
|---|---|---|---|
| 1 | Default 6-server sample audits in <8s with `All/Block/Review/Pass/Not indexed` counts, 6 rows, 30-day bars, expected verdicts | PASS | Live UI: 6 rows in **812 ms**; `weather-history` = Unreachable/BLOCK, `github`/`notion` = Reachable · needs sign-in, `firecrawl` = 36 tool-surface changes, `filesystem` = Not indexed (local package). Corroborated by `evidence/probe/latest.json` and `evidence/slice/results-desktop.png`. |
| 2 | `Inspect evidence` shows dated version/tool change naming tools, probe stats (`okCount`/`probes`, `p50Ms`), and a working Wellknown record link | PASS (with label note) | Live drawer for `context7` shows `query-docs`/`resolve-library-id`, 60/60, 88 ms, `2026-12-07`; `firecrawl` shows `firecrawl_search`, 61/61, 89 ms, `2026-12-10`. Record link resolves: `https://wellknown.network/agents/context7-mcp` and `.../firecrawl-mcp-server` both HTTP 200. See `evidence/slice/evidence-firecrawl.png`. |
| 3 | Custom `mcp.json` with unindexed local stdio package labeled `Not indexed (local package)` | PASS | Live UI + API: `@modelcontextprotocol/server-memory` → `unindexed`, statusLabel "Not indexed (local package)", with reason text explicitly stating it is not evidence of breakage. Never matched to a remote server. |
| 4 | `Find live replacement` for `weather-history` returns ≥1 live candidate with uptime; `Swap into config` rewrites editor and enables `Export cleaned mcp.json` | PASS (see P2 note) | Live: 5 live candidates (`weather-forecast-for-ai-agents` 100%, `weather-forecast-mcpgrid` 100%, …) each with `configEntry.url`; swap produced valid JSON with `weather-history` replaced (keys: context7, github, weather-forecast-for-ai-agents, memory, firecrawl) and the export control is present. API `POST /api/resolve` returns `candidates` with `successRate`/`p50Ms`/`configEntry`. |
| 5 | `POST /api/mcp` JSON-RPC `tools/list` and `tools/call` (`preflight_check`) | PASS | `tools/list` → `preflight_check`, `find_live_replacement`. `tools/call preflight_check` on a mixed config → summary `{review:1, unindexed:1}` with matching labels. `tools/call find_live_replacement` → 5 candidates. Malformed body → JSON-RPC `-32700` HTTP 400. |
| 6 | Desktop (1366×768) and mobile (390×844): zero console errors, zero horizontal overflow, ≥14px text, ≥44px primary tap targets | PASS | `node scripts/browser/probe.mjs` → `PROBE OK` (screenshots in `evaluation/probe-round1/`): 0 console errors, 0 bad requests, 0 overflow at 1440/1366/390, `smallTargets:0`, `small14Share:0`, only WARN is 57% monospace. Separate 1366×768 check: `scrollWidth 1366 == clientWidth 1366`. `python3 scripts/ui_lint.py` → `UI LINT OK`. |
| E1 | Malformed JSON / missing `mcpServers` shows inline error and keeps editor text | PASS | Live UI: `Invalid JSON: …` banner shown, editor text preserved; `{"foo":1}` → `Missing "mcpServers" object…`. API returns HTTP 400 with `"Missing \"mcpServers\" object."` / `"mcpServers" is empty…`. |
| E2 | Empty editor shows prompt and returns focus to editor | PASS | Live UI: prompt asks to paste an `mcp.json` or load a sample, and `document.activeElement` is the textarea after click. |

All 6 checks and both edge cases verified against the live build. The two non-blocking deviations are recorded under Findings (P2, P3) and do not break any stated behaviour.

## Product use verification

Ran the approved representative case end-to-end on the live build: pasted a custom 5-server `mcp.json` (`context7`, `github`, `weather-history`, `@modelcontextprotocol/server-memory`, `firecrawl`).

- Audit rendered 5 rows in ~1.35 s with summary `Block 1 / Review 3 / Not indexed 1`.
- `context7` evidence drawer showed the 2026-12-07 `4.9.0 → 4.9.7` change to `query-docs`/`resolve-library-id` with 60/60 probes and p50 88 ms; `firecrawl` showed 36 change events naming `firecrawl_search` with 61/61 probes. Both record links return HTTP 200.
- `Find live replacement` on `weather-history` surfaced live, uptime-bearing candidates; `Swap into config` rewrote the editor to valid JSON with the dead server replaced by `weather-forecast-for-ai-agents` (`https://emttn--weather-forecast.apify.actor/mcp`), and `Export cleaned mcp.json` was available. The exported textarea contents re-parse as valid JSON.
- Agent path works: `POST /api/mcp` `tools/list` + `tools/call preflight_check` return structured verdicts matching the web app.

Observed payoff (raw config → verified, cleaned config with zero CLI installs) is delivered. No fake telemetry: every figure is labeled "Observed by Wellknown" and traces to live `/status` + `/history` data; auth-gated servers show auth-boundary history instead of invented tool diffs.

## Visual & mobile check

- `evidence/slice/results-desktop.png`: clean editorial "ledger" layout — masthead, provenance tag, preloaded editor, red primary action, summary tabs, and a readable table with verdict stamps, 30-day strips, plain-English reasons, and per-row actions. No overlap or clipping; contrast reads comfortably.
- `evidence/slice/evidence-firecrawl.png`: expanded drawer is well organized (fact boxes, dated change list with version chips + hashes, record footer). Text legible; no overflow.
- `evidence/slice/results-mobile.png`: masthead stacks, full-width controls, summary tabs wrap, and each server collapses into a bordered card preserving verdict, strip, reason, and full-width actions — no horizontal overflow.
- My independent mobile/desktop captures in `evaluation/probe-round1/` and `evaluation/round1-after-swap.png` match these; the post-swap desktop view cleanly shows the replacement row in place. Aesthetic is deliberate (cream/print-ledger, serif + mono pairing), not the default near-black/cyan AI look.

## Findings

Non-blocking observations (do not affect the verdict):

- **P2 — replacement needs an extra explicit click.** Clicking `Find live replacement` opens the drawer with a prefilled capability query and a `Load live alternatives` button; `/api/resolve` fires only after that second click. `contracts/slice.md` check 4 implies candidates on the `Find live replacement` click itself. The flow is self-explanatory and completes the swap/export, so this is friction/wording, not a broken behaviour. Suggested: auto-run the query on drawer open, keeping the editable query + "Search again".
- **P3 — evidence link label.** The Wellknown record link is labeled `View full ledger on Wellknown`; `Observed by Wellknown` is adjacent plain text rather than the link's own label. The link is present, correct, and returns HTTP 200, so the functional intent is met; the copy just differs from the contract's literal wording.
- **P3 — monospace density.** Probe warns 57% of text is monospace. It is deliberate for a config/ledger tool and does not hurt legibility, but it is the builder's known WARN.

No P0 or P1 defects found: no console errors, no overflow at 1366×768 or 390px, no fabricated data, no false "Unreachable" on local packages, and all API/edge-case contracts hold.

Evidence cited: `evidence/probe/latest.json`, `evidence/slice/results-desktop.png`, `evidence/slice/evidence-firecrawl.png`, `evidence/slice/results-mobile.png`, `evidence/slice/notes.md`.
