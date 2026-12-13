# Idea A kill-criterion test: sample MCP config → Wellknown records

Date: 2026-12-13 (~14:0x UTC). Reviewer model: fresh-context independent (Qoder).
Method: built `evaluation/qoder/sample-config.json` (8 servers, realistic mix of remote URLs and npm packages), then for each entry queried `GET /search` (by name/URL/package), matched on exact `primaryEndpointUrl` or `npm:<pkg>`, and pulled `GET /agents/{id}/status` and `/history` with the keyed API (key never printed). Test result is what the API returned today, not an estimate.

## Sample config (8 servers)

firecrawl (remote), github (remote), stripe (npm `@stripe/mcp`), notion (remote), context7 (remote), memory (npm `@modelcontextprotocol/server-memory`), filesystem (npm `@modelcontextprotocol/server-filesystem`), weather-history (remote, known-dead).

## Per-server findings

| Config entry | Resolved record (handle) | Status | 30-day successRate | `tool_surface_changed` events | Notable event |
| --- | --- | --- | --- | --- | --- |
| firecrawl (remote) | `firecrawl-mcp-server` (`ag_8y5mpf25c7q8`) | live | 1.0 (61 probes, basis service) | 36 | 2026-12-10: v3.42.0 → v3.43.0, tool `firecrawl_search` changed |
| github (remote) | `github-mcp` (`ag_e958eyrgq9xp`) | live | 1.0 (60 probes, basis auth_boundary) | 0 | 21 `auth_posture_changed`, 8 `endpoint_added`, 3 `tls_changed`; no tool-surface events (auth-gated surface) |
| stripe (npm) | `stripe-stripe-mcp` (`ag_55rjvzqxrexm`) | unknown | null (0 probes, basis none) | 0 | "Distributed as a package to run locally; no network endpoint to check." — 0 history events |
| notion (remote) | `notion-mcp` (`ag_tgnevgpve74s`) | live | 1.0 (121 probes, basis auth_boundary) | 0 | 48 `auth_posture_changed`, 2 `tls_changed`; no tool-surface events (auth-gated surface) |
| context7 (remote) | `upstash-context7-mcp` (`ag_4rfxekkpsat5`) | live | 1.0 (61 probes, basis service) | 6 | 2026-12-07: v4.9.0 → v4.9.7, tools `query-docs` and `resolve-library-id` changed |
| memory (npm) | **none** — 404 on handle lookup; search returns only unrelated memory servers | — | — | — | Not indexed under `@modelcontextprotocol/server-memory` |
| filesystem (npm) | **none** — 404 on handle lookup; search returns only unrelated filesystem servers | — | — | — | Not indexed under `@modelcontextprotocol/server-filesystem` |
| weather-history (remote, dead) | `zovo-weather-history` (`ag_br7c2d4svtqr`) | unavailable | 0.0 (4 probes, basis none) | 0 | "5 consecutive checks failed; never seen responding (latest 6d ago)." |

## Counts against the kill criterion

Kill criterion (dossier): "if fewer than half of servers in a realistic config resolve to a Wellknown record with status/history, the verdicts are mostly unknown and the demo collapses."

- **Resolved to any record: 6 / 8 (75%)** — firecrawl, github, stripe, notion, context7, weather-history.
- **Record with status AND 30-day reliability AND ≥1 history event: 5 / 8 (62.5%)** — firecrawl, github, notion, context7, weather-history. Stripe resolves but is a local package with no probes and 0 history, so it fails the strict bar.
- **Record with ≥1 `tool_surface_changed` event: 2 / 8 (25%)** — firecrawl (36) and context7 (6). github and notion are auth-gated so their tool surface is never observed (`toolSurface` null).

**Kill criterion verdict: NOT triggered.** 6/8 resolve and 5/8 carry full status + reliability + history, above the "fewer than half" threshold.

## Caveats that matter for the build

1. **The two most common official reference servers (memory, filesystem) do not resolve.** Both are local stdio packages; Wellknown has no record and handle lookup 404s. A config dominated by local `npx` servers will produce many "not indexed" rows. The UI must say "not indexed" (not "dead") for these, and the demo config must lean on remote servers to stay rich.
2. **"Changed its tools N times" only applies to 2/8 here.** Auth-gated servers (github, notion) show frequent `auth_posture_changed` but zero tool-surface events. The headline reason must fall back to reachability + reliability + auth/TLS changes when no tool-surface history exists.
3. **Matching is the real engineering risk.** Exact-match worked for 6/8 only after searching by URL host or exact package string; naive name search (e.g. "memory", "github") surfaces many same-named servers. The product needs URL/package-first matching, then an ambiguity fallback.
4. `live` can mean "auth boundary answered 401" (github, notion basis `auth_boundary`). Copy must say "reachable / needs sign-in", not "working".
