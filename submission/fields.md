# Lablab.build Submission Fields: MCP Preflight

One final value per field, ready to paste into the Agent Stack 48 submission form.

## Project name
MCP Preflight

## Elevator pitch
Paste any mcp.json to audit live uptime, tool-surface drift, and auth history before connecting, then swap broken servers for live Wellknown alternatives in one click.

## Short description
Pre-connection trust and reliability audit for MCP configs backed by Wellknown's live probe ledger, plus a Streamable HTTP MCP endpoint for agents.

## About the project

### Inspiration
Developers routinely copy `mcp.json` snippets from repositories and blog posts into desktop MCP clients, IDE assistants, and autonomous agent pipelines. In practice, remote MCP servers silently go dark, sit behind undisclosed OAuth boundaries, or modify tool descriptions after initial approval ("rug pulls"). Local lockfile scanners only guard servers after installation and carry zero pre-connection probe history.

### What it does
MCP Preflight audits an entire `mcp.json` before your agent connects:
- **Instant verdict ledger:** Paste any config (or click **Run preflight check** on the preloaded 6-server sample) to get **Block**, **Review**, **Pass**, or **Not indexed** verdicts in under two seconds.
- **30-day probe strips & honest labels:** Renders daily probe bars, `okCount/probes` ratios, median latency (`p50Ms`), and distinguishes `Reachable · needs sign-in` (HTTP 401/403 auth boundaries) and `Not indexed (local package)` from dead endpoints.
- **Tool-surface diff inspection:** Expands `tool_surface_changed` ledger events naming the exact tools changed, added, or removed and flagging updates shipped without a version bump (such as Firecrawl's 36 tool-surface changes).
- **One-click live replacement:** Queries Wellknown for live alternatives, swaps a working endpoint straight into the config editor, and exports a cleaned `mcp.json`.
- **Agent-native MCP endpoint:** Exposes `preflight_check` and `find_live_replacement` at `POST /api/mcp` over Streamable HTTP JSON-RPC.

### How we built it
MCP Preflight is built with React, TypeScript, Vite, Vitest, and Node.js serverless functions deployed on Vercel (`api/preflight.ts`, `api/resolve.ts`, `api/mcp.ts`). The core resolution and verdict engine (`lib/wellknown.ts`, `lib/preflight.ts`) performs deterministic URL-hostname and exact `npm:`/`pypi:` package matching against Wellknown's 122,664-record index (`44,206` live), aggregates 30-day reliability and immutable history events, and applies rule-based verdicts without fabricated telemetry.

### Challenges we ran into
- **Avoiding false matches on local stdio packages:** Naive keyword searches for `@modelcontextprotocol/server-filesystem` or `server-memory` returned unrelated servers with similar words. We switched to strict hostname and exact `npm:`/`pypi:` matching so unindexed local packages are honestly labeled `Not indexed (local package)`.
- **Auth-gated servers vs. open tool surfaces:** Servers like GitHub and Notion answer HTTP 401/403 at their OAuth boundary (`basis: auth_boundary`) with zero observable tool schemas. We separated reachability from tool-surface inspection and surfaced `auth_posture_changed` and `tls_changed` counts instead of pretending to scan hidden tools.

### Accomplishments that we're proud of
- Audited a 6-server mixed config live in 1.87 s with zero login or CLI install.
- Surfaced real, verifiable `tool_surface_changed` events without version bumps directly from Wellknown's append-only ledger.
- Shipped 21 unit tests (`npm test`), 6 real-input live fixtures (`evaluation/fixture-results.md`), and full web + Streamable HTTP `/api/mcp` parity.

### What we learned
Pre-connection trust is mostly an evidence presentation problem: showing exact probe counts, distinguishing auth boundaries from dead endpoints, and pairing every failing row with a verified live replacement turns raw registry telemetry into an actionable workflow.

### What's next
- GitHub Action for pull-request `mcp.json` diff checks in CI.
- Saved watchlists with webhook notifications when a pinned server changes its tool surface.

## Built with
Wellknown, TypeScript, React, Vite, Node.js, Vitest, Vercel

## Event tracks & categories
- Primary Track: Tools & Toolkits for AI Agents
- Secondary / Special Track: Human+Tech Week (Human+AI Collaboration & Trust)
- Categories: Developer Tools, AI Agents, Security

## Try it out
- Live: https://mcp-preflight.vercel.app
- Code: https://github.com/Georgefifth/mcp-preflight
- Demo Application Platform: Vercel
- Judge instructions: Open https://mcp-preflight.vercel.app (no login needed) and click "Run preflight check" on the preloaded 6-server config. To test the agent interface, POST JSON-RPC `tools/list` or `tools/call` (`preflight_check`) to https://mcp-preflight.vercel.app/api/mcp.

## Video
Upload `submission/assets/demo.mp4` (69s, 1920x1080 H.264 MP4) directly to the Video Presentation field on lablab.build.

## Slides
Upload `submission/assets/slides.pdf` (6 pages, 16:9) directly to the Slide Presentation field on lablab.build.

## Cover image
Upload `submission/assets/thumbnail.png` (16:9, 2560x1440) to the Cover Image field on lablab.build.

## Image gallery
| File | Caption (max 140 chars) |
| --- | --- |
| submission/assets/gallery-1-audit-results.png | Instant 6-server audit with 30-day Wellknown probe strips and honest verdicts |
| submission/assets/gallery-2-tool-drift-evidence.png | Firecrawl tool-surface ledger from Wellknown showing silent updates without version bumps |
| submission/assets/gallery-3-live-replacement.png | One-click Wellknown live replacement lookup and config swap for an unreachable server |
| submission/assets/gallery-4-mobile-ledger.png | Responsive 390px mobile ledger view with zero horizontal overflow |
| submission/assets/gallery-5-agent-mcp-modal.png | Streamable HTTP /api/mcp configuration and curl check for AI agents |

## How we used Wellknown
Wellknown (`https://wellknown.network/api/v1`) is the observational backbone of MCP Preflight; none of the product's core verdicts or replacement workflows would work without its third-party probe ledger. During Stage 1 discovery (`evaluation/qoder/wellknown-probe.md`), we probed `/stats`, `/search`, `/resolve`, `/agents/{id}/status`, `/agents/{id}/history`, and `/agents/{id}/tools`, discovering real-world drift such as Firecrawl's 36 `tool_surface_changed` events (including changes shipped without a version bump) and verifying our kill criterion against an 8-server sample config (`evaluation/qoder/sample-findings.md`). In production (`lib/wellknown.ts`, `lib/preflight.ts`, `api/preflight.ts`, `api/resolve.ts`, `api/mcp.ts`), we integrate four Wellknown endpoints: `GET /search` for strict URL-hostname and `npm:`/`pypi:` package matching without false positives on unindexed local stdio servers; `GET /agents/{id}/status` for 30-day daily probe rollups (`days[]`), `okCount/probes` reliability, `p50Ms` latency, `hiddenText` checks, and `auth_boundary` vs. `service` distinction; `GET /agents/{id}/history` for immutable `tool_surface_changed`, `auth_posture_changed`, and `tls_changed` diff events surfaced in `src/components/EvidenceDrawer.tsx`; and `POST /resolve` (`requireLive: true`) enriched with `/status` metrics to power 1-click live swaps in `src/components/ReplacementDrawer.tsx`. Both the browser UI and our Streamable HTTP MCP tools (`preflight_check` and `find_live_replacement` in `api/mcp.ts`) share this exact Wellknown pipeline, verified across 21 unit tests (`tests/preflight.test.ts`) and 6 live fixture runs (`evaluation/fixture-results.md`).
