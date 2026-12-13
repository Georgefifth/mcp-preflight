# Evaluation fixture results — MCP Preflight

Every case below was executed with `curl` against the live `https://mcp-preflight.vercel.app`
on 2026-12-13 (UTC ~14:19–14:24). Observed responses are recorded verbatim; no case was
softened or removed after seeing the result.

| Fixture | Type | Endpoint | HTTP | Observed result | Verdict |
|------|------|----------|------|-----------------|---------|
| Case 1 | typical | POST /api/preflight | 200 (0.34s) | 3 servers: firecrawl `review` "Live · surface drifted" (36 tool-surface changes, latest 2026-12-10, changed `firecrawl_search`); context7 `review` (6 changes); github `review` "Reachable · needs sign-in" (60/60 checks hit HTTP 401/403). Summary review=3, block=0, unindexed=0. | pass |
| Case 2 | typical | POST /api/preflight + POST /api/resolve | 200 / 200 (0.34s / 0.88s) | Audit: weather-history `block` "Unreachable" ("never seen responding, latest 6d ago; 0 of 4 recent probes"), context7 `review`. Resolve returned 5 live candidates (precip, weather-forecast-mcp, weather-forecast-x402, …) each with successRate 1.0 and observed p50; in the UI `Swap into config` wrote the candidate URL into the editor and enabled `Export cleaned mcp.json`. | pass |
| Case 3 | hard | POST /api/preflight | 200 (0.63s) | 2 local stdio packages: memory and filesystem both `unindexed` → "Not indexed (local package)"; neither mislabeled Unreachable nor matched to a remote record. Summary unindexed=2. | pass |
| Case 4 | hard | POST /api/mcp (tools/call) | 200 (1.10s) | JSON-RPC 2.0 id=7 result.structuredContent: firecrawl `review` "Live · surface drifted", github `review` "Reachable · needs sign-in" — matches the web app. `initialize` → serverInfo {name: mcp-preflight, version: 1.0.0}, protocol 2025-03-26; `tools/list` → preflight_check, find_live_replacement. | pass |
| Case 5 | edge | POST /api/preflight | 400 (0.30s) | `{"error":"\"mcpServers\" is empty. Add at least one server."}` — clear explanatory rejection, no silent zero-row render. | pass |
| Case 6 | negative | POST /api/preflight | 400 (0.30s) | Non-JSON string body → `{"error":"Invalid JSON: Expected property name or '}' in JSON at position 2 (line 1 column 3)"}`. Case 6b: a malformed raw object body is rejected by the Vercel JSON body parser with HTTP 400 (empty body); the frontend parses client-side first and shows the inline banner before sending. Neither crashes nor hangs. | pass |

Notes: `p50Ms`/`okCount`/`probes` values are all served live by the Wellknown API and labeled
"Observed by Wellknown" in the UI — no fabricated telemetry. All six cases returned within
1.1s, well under the 8s first-check budget.
