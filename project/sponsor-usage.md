# Sponsor tool usage log

## Plan
MCP Preflight is built directly on the **Wellknown** live index (`https://wellknown.network/api/v1`) across four core capabilities:
1. **Deterministic Record Resolution (`GET /search`)**: `lib/wellknown.ts` queries Wellknown by normalized endpoint URL hostname or exact `npm:<package>` identifier (falling back carefully to name only when unambiguous) so pasted `mcp.json` entries resolve accurately without false positives on local stdio packages.
2. **30-Day Observed Reliability (`GET /agents/{id}/status`)**: Powers the `incident.io`-style 30-day daily probe bar strip (`days[]`), `okCount`/`probes` ratios, `p50Ms` latency, and honest `basis` distinction (`auth_boundary` vs `service` vs `none`).
3. **Immutable Event History (`GET /agents/{id}/history`)**: Extracts `tool_surface_changed` events (version transitions, SHA hash changes, and exact tool names added/changed/removed), plus `auth_posture_changed` and `tls_changed` events to flag silent tool drift before connection.
4. **Live Replacement Discovery (`POST /resolve`)**: Powers `api/resolve.ts` and the `Find live replacement` drawer so users can swap unreachable or high-drift servers with live (`requireLive: true`), Wellknown-observed alternatives in one click.

## Entries
- 2026-12-13 | Stage 1 | Live API probe (`GET /search`, `/status`, `/history`, `/tools`, `POST /resolve`) | Verified 122,664 records, 44,206 live, real `tool_surface_changed` diffs on `firecrawl-mcp-server` (36 events) and `upstash-context7-mcp` (6 events), and 0.5s `/resolve` latency; disproved Idea C and validated Idea A kill criterion (6/8 resolve, 5/8 full history) | `evaluation/qoder/wellknown-probe.md`, `evaluation/qoder/sample-findings.md`
- 2026-12-13 | Stage 3 | Production Wellknown client, deterministic verdicts, live replacement, and `/api/mcp` | Built URL/package-first resolution, 30-day daily probe strip, `auth_boundary` honesty, `tool_surface_changed` version/tool diff drawer, and `POST /resolve` live swapper deployed on Vercel | `lib/wellknown.ts`, `lib/preflight.ts`, `api/preflight.ts`, `api/resolve.ts`, `api/mcp.ts`, `src/components/EvidenceDrawer.tsx`
