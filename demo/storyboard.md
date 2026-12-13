# Demo storyboard: MCP Preflight

Total duration: 69 seconds (under 180s limit). 57% live product footage; first live beat starts at 8.6s.
Every number and claim is verified in `project/claims.md`.

| start | end | type | on screen | narration (plain English, active voice) |
|---|---|---|---|---|
| 0 | 9 | slide | CardFlipStamp: clean `mcp.json` snippet flips to reveal `36 tool changes · 1 dead server` and crimson `AUDIT FIRST` stamp | Copying an MCP config looks clean on paper, until a remote server dies or silently changes its tools after approval. |
| 9 | 18 | live | FullBleedStage (`live-audit`): open `mcp-preflight.vercel.app`, click `Run preflight check`, 6 verdicts & 30-day probe strips appear | Open MCP Preflight and click Run preflight check. Within two seconds, Wellknown probes score all 6 servers. |
| 18 | 30 | live | FullBleedStage (`live-evidence`): expand Firecrawl evidence drawer highlighting tool-surface changes without a version bump | Firecrawl shows 36 tool-surface changes, including updates without a version bump, while GitHub is honestly marked reachable needs sign-in. |
| 30 | 39 | live | FullBleedStage (`live-replace`): click `Find live replacement` on unreachable `weather-history`, click `Swap into config`, export banner appears | For the unreachable weather server, one click resolves live verified alternatives from Wellknown and swaps a working endpoint into your config. |
| 39 | 48 | live | FullBleedStage (`live-agent-mcp`): open `Connect an agent (MCP)` modal showing `/api/mcp` config and curl check | AI agents can run the exact same audit programmatically over our Streamable HTTP MCP endpoint before connecting. |
| 48 | 60 | slide | LiveDataFlow: 4-step pipeline (`Parse Config` → `URL / Pkg Match` → `Probes & History` → `Resolve & Swap`) with verified payload chips | Under the hood, our serverless engine queries Wellknown's 122,664 records for live uptime, immutable tool-surface events, and verified replacements. |
| 60 | 69 | title | CallbackClosing: `Blind mcp.json → Verified & swapped` with Live URL `mcp-preflight.vercel.app` and GitHub `github.com/Georgefifth/mcp-preflight` | Audit any MCP config in seconds with zero setup at mcp-preflight.vercel.app. |
