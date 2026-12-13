# Brief

- Selected idea ID: A
- One-sentence pitch: Paste any MCP config to audit every server's live uptime, tool-surface drift, and auth history before connecting, and swap broken servers instantly.
- Primary user: A developer pasting an `mcp.json` / Claude Desktop / Cursor config with 4–8 third-party MCP servers before wiring them into an AI agent.
- Problem: Remote MCP servers silently go offline, sit behind unadvertised auth gates, or change tool definitions after approval ("rug pulls"), and developers have no pre-connect way to inspect a whole config's track record.
- Core flow: 1) Paste `mcp.json` or load a real sample config; 2) Resolve each server by URL/package/name against Wellknown and pull status, 30-day reliability, and event history; 3) Show Pass / Review / Block / Not indexed verdicts with 30-day daily bars and plain-English reasons; 4) Expand tool-surface/auth/TLS diffs and click "Find live replacement" on any flagged server to swap in a live alternative and export cleaned `mcp.json`; 5) Expose the same check over HTTP and Streamable MCP (`/api/mcp`) for agents.
- Instant demo path: Open the live app (6-server mixed config preloaded), click "Run preflight check", see Block / Review / Pass / Not indexed verdicts in under 5 seconds, expand Firecrawl's 36 tool-surface changes, and swap the dead weather server for a live Wellknown-verified replacement.
- Track: Track 02 — Tools & Toolkits for AI Agents (secondary: Wellknown Best Use + Human+Tech Week trust/oversight)

## Out of scope
- Continuous background monitoring, scheduled cron scans, or Slack/email webhook alerting
- Executing arbitrary third-party MCP tools using user OAuth tokens or secrets
- Local stdio process sandboxing, proxying, or runtime JSON-RPC interception

## What a judge should remember
Before your agent connects to third-party MCP tools, MCP Preflight turns months of Wellknown observed uptime, auth posture, and tool-surface history into an instant, actionable config audit and live replacement workflow—usable by both humans in the browser and AI agents via `/api/mcp`.
