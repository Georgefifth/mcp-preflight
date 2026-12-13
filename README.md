# MCP Preflight

**Audit every MCP server's live uptime, tool-surface drift, and auth posture before your agent connects — and swap broken servers for live alternatives in one click.**

- **Live Demo (no login):** https://mcp-preflight.vercel.app
- **Agent MCP Endpoint:** `POST https://mcp-preflight.vercel.app/api/mcp`
- **Track:** Tools & Toolkits for AI Agents (Agent Stack 48) · Wellknown Technology

---

## Why MCP Preflight

Developers routinely copy `mcp.json` snippets from blogs and repositories into IDE assistants, desktop MCP clients, or autonomous agent workflows. Once wired up, remote MCP servers silently go offline, sit behind unadvertised OAuth boundaries, or modify tool descriptions after initial approval ("rug pulls"). Local lockfile scanners only protect servers you have already connected, from that moment onward.

MCP Preflight queries **Wellknown's** live third-party observation ledger (`https://wellknown.network/api/v1`) to audit an entire `mcp.json` *before* connecting:

- **Honest verdicts:** Separates **Block** (`Unreachable` or hidden prompt text), **Review** (`Live · surface drifted` or `Reachable · needs sign-in`), **Pass** (`Live · stable`), and **Not indexed** (local `npx`/`uvx` stdio packages that cannot be remotely probed).
- **30-day probe strips & diffs:** Renders daily probe bars, `okCount/probes` ratios, median latency (`p50Ms`), and exact `tool_surface_changed` events naming modified tools and version bumps (including changes shipped without a version bump).
- **One-click live swap:** Calls Wellknown `POST /resolve` (`requireLive: true`) to surface verified live alternatives and replace broken servers directly in the config editor.
- **Usable by AI agents too:** Exposes `preflight_check` and `find_live_replacement` via a Streamable HTTP JSON-RPC MCP endpoint (`/api/mcp`).

---

## Instant 10-Second Demo Path

1. Open https://mcp-preflight.vercel.app (no login or API key required).
2. Click **Run preflight check** on the preloaded 6-server `mcp.json`.
3. Inspect Firecrawl's `tool_surface_changed` history (including changes without a version bump), see GitHub/Notion labeled `Reachable · needs sign-in` and local `filesystem` honestly marked `Not indexed (local package)`.
4. Click **Find live replacement** on the unreachable `weather-history` server, pick a live Wellknown alternative, click **Swap into config**, and export the cleaned `mcp.json`.

---

## How Wellknown Is Used

| File | Wellknown Endpoint | Purpose |
| --- | --- | --- |
| [`lib/wellknown.ts`](lib/wellknown.ts) | `GET /api/v1/search` | Deterministic URL-hostname and exact `npm:`/`pypi:` package matching without false positives |
| [`lib/wellknown.ts`](lib/wellknown.ts) | `GET /api/v1/agents/{id}/status` | 30-day daily probe rollups (`days`), `successRate`, `p50Ms`, `basis` (`service` vs `auth_boundary`), and `hiddenText` |
| [`lib/wellknown.ts`](lib/wellknown.ts) | `GET /api/v1/agents/{id}/history` | Immutable ledger events (`tool_surface_changed`, `auth_posture_changed`, `tls_changed`) with tool names and version diffs |
| [`lib/wellknown.ts`](lib/wellknown.ts) | `POST /api/v1/resolve` | Live alternative lookup (`requireLive: true`) enriched with `/status` metrics |

---

## Connect an AI Agent via MCP

Add MCP Preflight to any MCP-compatible client:

```json
{
  "mcpServers": {
    "mcp-preflight": {
      "url": "https://mcp-preflight.vercel.app/api/mcp"
    }
  }
}
```

Test from the command line:

```bash
curl -s -X POST "https://mcp-preflight.vercel.app/api/mcp" \
  -H "Content-Type: application/json" \
  -d '{"jsonrpc":"2.0","id":1,"method":"tools/list"}'
```

---

## Run Locally

Built with React, TypeScript, Vite, Vitest, and Vercel Serverless Functions.

```bash
npm install
npm test        # 21 unit tests
npm run build
npm run dev     # http://localhost:5173 (serves UI + /api/preflight, /api/resolve, /api/mcp)
```

Optional: set `WELLKNOWN_API_KEY` in your shell environment for the higher keyed Wellknown rate limit (anonymous fallback works out of the box for local evaluation).
