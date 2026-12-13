# Evaluation fixtures — MCP Preflight

Six real-input cases exercised against the live deployment `https://mcp-preflight.vercel.app`.
Inputs are real `mcp.json` shapes taken from public MCP server documentation; the builder did
not author the endpoint URLs. Public sources cited per case.

## Cases

- Case 1 (typical): Paste a real 3-server remote `mcp.json` — Firecrawl (`https://mcp.firecrawl.dev/v2/mcp`), Context7 (`https://mcp.context7.com/mcp`), GitHub Copilot (`https://api.githubcopilot.com/mcp`) — and click `Run preflight check`. Source: https://docs.firecrawl.dev/mcp-server , https://github.com/upstash/context7 , https://github.com/github/github-mcp-server
- Case 2 (typical): Paste a config pairing a dead remote endpoint `weather-history` (`https://weather-history.zovo.one/mcp`) with a live drifting server Context7, run the audit, then click `Find live replacement` and swap a live candidate via `POST /api/resolve`. Source: https://wellknown.network/docs/api
- Case 3 (hard): Paste a remote+local mix containing unindexed stdio packages `@modelcontextprotocol/server-memory` and `@modelcontextprotocol/server-filesystem`; both must be labeled `Not indexed (local package)`, never `Unreachable` or falsely matched. Source: https://github.com/modelcontextprotocol/servers
- Case 4 (hard): Call the Streamable HTTP MCP endpoint `POST /api/mcp` with JSON-RPC `tools/call` → `preflight_check` for a Firecrawl + GitHub Copilot config; verdicts must mirror the web app. Source: https://modelcontextprotocol.io/specification/2025-03-26
- Case 5 (edge): Paste a structurally valid but empty config `{"mcpServers": {}}`; the API must reject it with a clear explainable error, not render zero rows silently. Source: https://wellknown.network/docs/api
- Case 6 (negative): Send malformed JSON (unbalanced braces / a non-JSON string body) to `POST /api/preflight`; the endpoint must return a 400 with an explanatory message and never crash or hang. Source: https://wellknown.network/docs/api
