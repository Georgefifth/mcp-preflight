# Spec: MCP Preflight

## Users and stories
- As a developer wiring third-party MCP servers into Claude Desktop or Cursor, I want to paste my `mcp.json` and immediately see which servers are unreachable, require sign-in, or silently changed their tool definitions so that I do not connect a broken or rug-pulled server. Accepted when clicking `Run preflight check` on a 6-server config returns per-server verdicts, 30-day reliability bars, and plain-English reasons in under 5 seconds.
- As an engineer whose config includes a dead or drifting MCP server, I want to find a live Wellknown-verified alternative and swap it directly into my config so that I leave with a working `mcp.json`. Accepted when clicking `Find live replacement` returns live candidates and `Swap into config` updates the editor and enables `Export cleaned mcp.json`.
- As a developer auditing a config that mixes remote URLs and local `npx` packages, I want unindexed local packages clearly labeled `Not indexed` rather than falsely matched to unrelated servers or marked dead. Accepted when `@modelcontextprotocol/server-filesystem` renders as `Not indexed (local package)` with zero false Wellknown handle.
- As an AI agent or orchestrator builder, I want to call MCP Preflight over HTTP (`POST /api/preflight`) or Streamable MCP (`POST /api/mcp`) so that an agent can check tool trust programmatically before connecting. Accepted when `POST /api/mcp` responds to `initialize`, `tools/list`, and `tools/call` (`preflight_check`).

## Core flow
1. Open the app where a realistic 6-server `mcp.json` (`firecrawl`, `context7`, `github`, `notion`, `weather-history`, `filesystem`) is preloaded, or paste any custom `mcp.json` / pick the `Remote Auth & Drift` preset.
2. Click `Run preflight check` (`POST /api/preflight`).
3. The server parses `mcpServers`, resolves each entry against Wellknown (`GET /search` using URL-host / exact npm package matching first, avoiding naive name collisions), and fetches `/agents/{id}/status` + `/agents/{id}/history`.
4. Deterministic verdict rules classify each server as `Block` (unavailable / 0% recent success), `Review` (tool-surface changes observed or auth-gated boundary / repeated auth posture changes), `Pass` (live, high 30-day reliability, stable surface), or `Not indexed` (unindexed local stdio package or unknown endpoint).
5. Expand any row to inspect observed Wellknown history (`tool_surface_changed` dates, version transitions, changed tool names, `auth_posture_changed`, `tls_changed`, 30-day probe counts, and direct Wellknown record link), or click `Find live replacement` (`POST /api/resolve`) to swap in a live alternative and copy/download the cleaned `mcp.json`.

## Product value
- Current workflow: Developers copy `mcp.json` snippets from GitHub READMEs or Reddit, connect them blindly in Cursor/Claude Desktop, and only discover dead endpoints or silent tool drift when an agent call hangs or misbehaves (`r/mcp` threads cited in `project/ideas.md`); alternatively they look up each server one-by-one on registries or install local CLI scanners like `mcp-scan` that lack pre-connection historical probes.
- Representative case: Audit a developer's custom 5-server `mcp.json` containing a mix of remote URLs (including one live drifting server like `https://mcp.context7.com/mcp`, one auth-gated server like `https://api.githubcopilot.com/mcp`, one dead endpoint like `https://weather-history.zovo.one/mcp`) and one unindexed local stdio package (`@modelcontextprotocol/server-memory`), inspect the exact changed tool names on the drifting server, replace the dead server via capability resolution, and copy the cleaned JSON.
- Required capabilities: Accurate URL/package-to-Wellknown matching without false positives, parallel `/status` and `/history` fetching, honest verdict classification distinguishing `Reachable · needs sign-in` and `Not indexed` from `Unreachable`, expandable `tool_surface_changed` diff evidence, live `/resolve` replacement lookup, 1-click config swap + export, and programmatic `/api/mcp` tool exposure.
- Observable payoff: A stranger goes from raw `mcp.json` to a verified, cleaned config in under 30 seconds without installing any CLI or reading raw JSON API responses. Falsified if >=30% of real remote servers fail to resolve accurately, if local stdio servers are mislabeled as dead, or if replacement candidates are unreachable.
- Next use or one-off payoff: Delivers the complete config-audit payoff in one session via exported `mcp.json`, and supports ongoing reuse whenever a developer adds a new server or connects their agent directly to `POST /api/mcp`.

## Architecture
- **Browser UI (React 19 + Vite + TypeScript)**: Renders the Civic Ledger workspace, 30-day probe bar strips, expandable evidence drawers, live swap editor, and Agent MCP modal. Runs in the browser.
- **Serverless API & MCP Endpoint (`api/preflight.ts`, `api/resolve.ts`, `api/mcp.ts` on Vercel, mounted locally via Vite middleware during dev)**: Parses configs, matches entries to Wellknown records, aggregates status/history, computes verdicts, and exposes Streamable HTTP MCP tools. Runs on our server (keeps `WELLKNOWN_API_KEY` server-side).
- **Wellknown Live Index (`https://wellknown.network/api/v1`)**: Third-party source of truth providing `/search`, `/resolve`, `/agents/{id}/status`, `/agents/{id}/history`, and `/agents/{id}/tools`. Third party.

## Judge-runnability
- Public URL, no login: Deployed to Vercel (`live_url` in `project/config.json`), zero login, preloaded sample config works immediately.
- Local run: `npm install`, `npm run dev` (works anonymously against Wellknown at 30 req/min even if `WELLKNOWN_API_KEY` is not set locally; uses key when present), `npm test`.
- External services, their quotas and the fallback if they fail: Wellknown API (`120 req/min` keyed, `30 req/min` anonymous). If a single `/history` or `/status` call times out or hits rate limits, the server degrades that row gracefully to partial status with a clear message rather than failing the whole config check, and caches identical record lookups in-memory per serverless instance.

## Data
- No user accounts or persistent database. Pasted `mcp.json` configs are processed statelessly per request and never stored server-side.
- Sample presets in `lib/sample-configs.ts` use real public MCP endpoints verified against Wellknown on 2026-12-13 (`firecrawl-mcp-server`, `upstash-context7-mcp`, `github-mcp`, `notion-mcp`, `zovo-weather-history`, plus local `@modelcontextprotocol/server-filesystem`), never fabricated telemetry. Every metric displayed (`probes`, `okCount`, `p50Ms`, `tool_surface_changed`) comes directly from Wellknown API responses and is labeled `"Observed by Wellknown"`.

## Risks
| Risk | Likelihood | Mitigation | Cut line |
|---|---|---|---|
| Naive `/search` name matching hits unrelated servers | High | Match URL hostname / exact `npm:<pkg>` against `primaryEndpointUrl` and `endpoints` first; return `unindexed` if no high-confidence match | Drop fuzzy fallback for local packages |
| Auth-gated servers (`github`, `notion`) have 0 `tool_surface_changed` events | High | Classify `auth_boundary` honestly as `Reachable · needs sign-in` and surface `auth_posture_changed` / `tls_changed` counts instead | Do not fabricate tool diffs |
| Wellknown rate limit or slow response on 8+ servers | Medium | Bound concurrency (`Promise.all` with per-request 8s timeout) and deduplicate repeated handles | Cap config batch at 15 servers with clear note |

## Sponsor tool plan
Use Wellknown (`https://wellknown.network/api/v1`) as the exclusive observational engine: `/search` for deterministic record resolution, `/agents/{id}/status` for 30-day daily probe rollups (`days`, `successRate`, `p50Ms`, `basis`), `/agents/{id}/history` for immutable `tool_surface_changed` / `auth_posture_changed` / `tls_changed` events, and `POST /resolve` for live replacement discovery. Documented in `project/sponsor-usage.md`.

## Out of scope
- Continuous background monitoring, scheduled cron scans, or Slack/email webhook alerting
- Executing arbitrary third-party MCP tools using user OAuth tokens or secrets
- Local stdio process sandboxing, proxying, or runtime JSON-RPC interception
