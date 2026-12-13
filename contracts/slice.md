# Contract: Slice (MCP Preflight)

Written by the builder, reviewed by the evaluator BEFORE any code is written.
Each line is a behaviour the evaluator can check in a real browser or with a command.

## Scope
Covers the end-to-end MCP Preflight web workspace (`POST /api/preflight`, `POST /api/resolve`) and Streamable HTTP MCP server (`POST /api/mcp`), including instant sample audit, custom `mcp.json` handling, honest unindexed local package treatment, tool-surface evidence inspection, live replacement swap + export, and malformed JSON error handling.

## Checks
- [x] Given a first-time visitor on the live URL with the preloaded 6-server `mcp.json`, when they click `Run preflight check`, then within 8 seconds the summary counts (`All`, `Block`, `Review`, `Pass`, `Not indexed`) and 6 server rows render with 30-day reliability bars and plain-English verdicts (`firecrawl` shows tool-surface changes, `weather-history` is blocked as unreachable, `github`/`notion` show `Reachable · needs sign-in`).
- [x] Given the audit results for a server with `tool_surface_changed` events (e.g. `firecrawl` or `context7`), when the user clicks `Inspect evidence`, then the expanded drawer displays at least one dated version/tool change naming specific tools (such as `firecrawl_search` or `query-docs`), probe statistics (`okCount`/`probes`, `p50Ms`), and a working link to the Wellknown record labeled `"Observed by Wellknown"`.
- [x] Given a custom `mcp.json` pasted by the user containing an unindexed local stdio package (`@modelcontextprotocol/server-memory`), when they click `Run preflight check`, then that row is labeled `Not indexed` (local package) rather than `Unreachable` or matched to an unrelated remote server.
- [x] Given a flagged or dead server (`weather-history`), when the user clicks `Find live replacement`, then `POST /api/resolve` returns at least 1 live Wellknown candidate with observed uptime; clicking `Swap into config` updates the `mcp.json` editor with the replacement entry and enables `Export cleaned mcp.json`.
- [x] Given an AI agent or `curl` client calling `POST /api/mcp` with JSON-RPC `tools/list` and `tools/call` (`preflight_check`), when given a valid `mcpServers` config, then it returns structured JSON verdicts matching the web app.
- [x] Given the live site at desktop (`1366x768`) and mobile (`390x844`) viewports, when checked with `scripts/browser/probe.mjs` and `scripts/ui_lint.py`, then there are zero console errors, zero horizontal overflow, legible `>=14px` text, and `>=44px` primary tap targets.

## Edge cases
- [x] Given malformed JSON or a JSON object missing `mcpServers` in the editor, when the user clicks `Run preflight check`, then an inline error banner explains what is wrong (`Invalid JSON` or `Missing "mcpServers" object`) without crashing or wiping the editor text.
- [x] Given an empty editor, when the user clicks `Run preflight check`, then a clear prompt tells them to paste an `mcp.json` or load a sample and places focus back in the editor.

## Not in this contract
- Background cron monitoring, Slack/email alerts, or executing third-party tools with user credentials.
