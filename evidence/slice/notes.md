# Slice notes: MCP Preflight (Stage 3)

- Live URL: https://mcp-preflight.vercel.app (HTTP 200)
- Verified live endpoints on 2026-12-13:
  - `POST /api/preflight`: audited the 6-server mixed config in 1.87 s (`firecrawl` -> `review` / 36 tool-surface changes; `context7` -> `review` / 6 tool-surface changes; `github` -> `review` / `Reachable · needs sign-in`, 60/60 auth boundary; `notion` -> `review` / `Reachable · needs sign-in`, 121/121 auth boundary; `weather-history` -> `block` / `Unreachable`, 0/4 probes; `filesystem` -> `unindexed` / `Not indexed (local package)`).
  - `POST /api/resolve`: returned 5 live Wellknown weather candidates (`weather-forecast-for-ai-agents`, `weather-forecast-x402`, `weather-forecast-mcpgrid`, etc.) with observed reliability and swap-ready `configEntry`.
  - `POST /api/mcp`: JSON-RPC `tools/list` (`preflight_check`, `find_live_replacement`) and `tools/call` verified live against `context7`.
- Visual & browser verification:
  - `node scripts/browser/probe.mjs https://mcp-preflight.vercel.app --out evidence/probe` -> `PROBE OK` (0 console errors, 0 bad requests, 0 overflow on 1440px, 1366px, and 390px mobile, 0 small targets).
  - Interactive Playwright screenshots captured and visually inspected: `evidence/slice/results-desktop.png`, `evidence/slice/evidence-firecrawl.png`, `evidence/slice/replace-weather.png`, `evidence/slice/results-mobile.png`.
  - `python3 scripts/ui_lint.py` -> `UI LINT OK`.
