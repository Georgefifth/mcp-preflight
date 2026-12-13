# UX contract: MCP Preflight

This is the acceptance contract for the front end. The evaluator grades the product against it.

## Screens
One primary workspace screen plus one lightweight modal for agent integration.

| Screen / Surface | Purpose in a sentence | Primary action (verb phrase) | Reached from |
|---|---|---|---|
| Preflight Ledger (Home) | Paste an `mcp.json` config, inspect per-server Wellknown verdicts, and swap broken servers | Run preflight check | Landing URL |
| Evidence & Replacement Drawers (Inline row expansion) | Inspect exact tool-surface/auth diffs or pick a live verified replacement | Swap into config | Clicking `Inspect evidence` or `Find live replacement` on a table row |
| Connect an Agent Modal | Copy the Streamable HTTP MCP config or curl call so AI agents can run preflight directly | Copy MCP config | Header `Connect an agent` button |

## First 30 seconds
- 0–5s: The visitor sees the `MCP Preflight` masthead, a clear one-line explanation ("Audit every MCP server's live uptime, tool-surface drift, and auth history before your agent connects"), and a preloaded 6-server `mcp.json` editor with the red `Run preflight check` button.
- 5–15s: They click `Run preflight check` (no account, no key, no setup). Within 5 seconds, the verdict summary bar (`Block`, `Review`, `Pass`, `Not indexed`) and 6 server rows appear above/near the fold with 30-day daily reliability bars and plain-English reasons.
- 15–30s: They expand Firecrawl to read the exact `tool_surface_changed` history (e.g., `v3.42.0 -> v3.43.0`, `firecrawl_search` changed), or click `Find live replacement` on the dead weather server (`weather-history`) to swap in a live alternative and export a cleaned `mcp.json`.

## Plain-language glossary
| Internal concept | What the UI says | Where |
|---|---|---|
| `tool_surface_changed` | Tool definitions changed | Verdict reason & Evidence drawer |
| `basis: auth_boundary` (HTTP 401/403) | Reachable · needs sign-in | Server status sublabel |
| `status: unavailable` | Unreachable | Verdict reason & status sublabel |
| Unindexed local `npx` package | Not indexed (local package) | Verdict stamp & summary tab |
| `POST /resolve` candidate | Live replacement | Action button & Replacement drawer |
| `auth_posture_changed` | Auth posture updates | Evidence drawer |

## States
| Screen | Empty | Loading | Success | Error / bad input |
|---|---|---|---|---|
| Preflight Ledger | Preloaded with realistic 6-server sample config; clearing textarea disables nothing and shows prompt `"Paste an mcp.json object with mcpServers to audit"` | Button shows `"Checking Wellknown index…"` with subtle progress indicator; rows show skeleton bars | Summary tabs with counts, `Export cleaned mcp.json` button, and full audit table with 30-day bars | Invalid JSON or missing `mcpServers` renders an inline `#D7261E` banner explaining exact syntax issue (`"Invalid JSON: expected an mcpServers object"`) and keeps input editable; API timeout shows retry button |
| Replacement Drawer | Prompt to click `Find live replacement` | Inline `"Searching live alternatives…"` row | Up to 3 live candidates with 30-day uptime, p50 latency, and `Swap into config` button | `"No live replacement matched automatically — try editing the capability query"` with editable capability input |

## Mobile (390px)
At `390px` viewport width, the masthead stacks cleanly, the `mcp.json` textarea and `Run preflight check` button span full width (`min-height: 44px` tap target), summary tabs wrap cleanly into two rows, and each server row collapses from a horizontal table row into a clean bordered ledger card preserving verdict stamp, 30-day strip, reason, and full-width action button with zero horizontal overflow.

## Stranger test
The evaluator receives ONLY the live URL and the one-sentence pitch. Task: Audit the sample `mcp.json` config, inspect why Firecrawl is flagged for review, replace the dead server with a live alternative, and export the cleaned `mcp.json`.
Pass = completes it in under 3 minutes with no more than 1 hesitation (a pause over 5 seconds or a wrong click).
