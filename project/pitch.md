# Pitch: MCP Preflight

## Problem
Developers regularly paste `mcp.json` snippets from blogs, READMEs, and registries into Claude Desktop, Cursor, or agent pipelines. Behind those configs, remote MCP servers silently go offline, sit behind unadvertised OAuth boundaries, or change their tool definitions after approval ("rug pulls")—yet existing tools either check nothing before connecting or require local CLI installation with zero historical memory.

## First product action
Open MCP Preflight in any browser (no login, no install), where a realistic 6-server `mcp.json` is already loaded—or paste your own—and click **Run preflight check**.

## Visible payoff
Within seconds, each server receives a clear **Pass / Review / Block / Not indexed** verdict backed by Wellknown's third-party observation ledger: 30-day daily probe bars, honest auth status (`Reachable · needs sign-in`), exact `tool_surface_changed` diffs naming modified tools, and one-click **Find live replacement** + **Swap into config** to export a clean, working `mcp.json`. AI agents can call the exact same audit via `POST /api/mcp`.
