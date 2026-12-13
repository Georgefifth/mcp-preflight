# Candidate ideas

## Track comparison

| Track or prize | Requirements | Judging criteria | Opportunity and risk | Official source |
| --- | --- | --- | --- | --- |
| Track 02 Tools & Toolkits | API/MCP/SDK/toolkit; show it used by an agent or in an agentic workflow | 4 × 25%: application of tech, presentation, business value, originality | Best fit for ~2h left: a tool on one sponsor API can be fully working. Risk: looks like "a wrapper" unless it adds a judgement layer | project/devpost/overview.txt (Track 02, FAQ) |
| Track 01 Specialized Agents | Vertical agent for a defined workflow; depth and reliability | same | Crowded with chat-style agents; real vertical data hard to get in 2h | overview.txt (Track 01) |
| Wellknown prize ($588/member) | "Best use of Wellknown technology" | sponsor judgement | Few teams will use observed history (status/reliability/tool-surface events). Strong if core flow depends on it | overview.txt (Prizes) |
| Human+Tech Week ($399 ticket) | Human agency, trust, oversight | same + adoption path | "Human+AI Collaboration & Trust" lines up with a human-in-the-loop trust check | overview.txt (Special track) |
| Sandcovery / BoxLite | Use their sandboxes | sponsor judgement | Account + coupon setup costs time we do not have | overview.txt (Technology) |

Time budget: deadline 2026-12-13 17:00 CET (00:00 +08). Intake at 21:43 +08 → ~2h15m: idea pick 15 min, slice 60 min, deploy + check 15 min, video + PDF + form 30 min.

## Search and rejections

Searched r/mcp, Invariant Labs research, Simon Willison, GitHub, and probed the Wellknown API live with our key (2026-12-13).

Public evidence:
- r/mcp "One of my MCP servers died overnight so I went…" — https://www.reddit.com/r/mcp/comments/1w9f4rq/one_of_my_mcp_servers_died_overnight_so_i_went/ (a builder's remote MCP server silently went down; they had to build their own checker).
- r/mcp "How are you dealing with MCP tools changing their…" — https://www.reddit.com/r/mcp/comments/1v5rn4v/how_are_you_dealing_with_mcp_tools_changing_their/ (tool definitions change after approval; people ask for a way to notice).
- r/mcp "I kept worrying about MCP servers silently…" — https://www.reddit.com/r/mcp/comments/1v7kbyx/i_kept_worrying_about_mcp_servers_silently/ (builder wrote a pinning tool for silent changes).
- r/mcp "1 in 9 servers in the official MCP registry is…" — https://www.reddit.com/r/mcp/comments/1xawbyv/1_in_9_servers_in_the_official_mcp_registry_is/ (registry audit: a meaningful share of listed servers do not work).
- Invariant Labs, Tool Poisoning Attacks — https://invariantlabs.ai/blog/mcp-security-notification-tool-poisoning-attacks ("rug pull": a server changes a tool description after the user approved it).
- Simon Willison on MCP prompt injection — https://simonwillison.net/2025/Apr/9/mcp-prompt-injection/
- Prior art: mcp-scan https://github.com/invariantlabs-ai/mcp-scan (local scanner + tool pinning; needs install and only sees servers you already connected).

Wellknown live probe (evaluation/qoder/wellknown-probe.md has the co-pilot's independent probe):
- `GET /search` returns status (live / unavailable / unknown), reliability signals, package facts; `GET /agents/{id}/status` returns 30-day probes, success rate, p50 latency per day; `GET /agents/{id}/history` returns `tool_surface_changed` events with names of tools added/removed/changed and server version before/after, plus `auth_posture_changed`, `tls_changed`, `hidden_text_changed`, `ownership_changed`; `POST /resolve` ranks live candidates for a need.
- Real drift exists: `firecrawl-mcp-server` 36 tool-surface changes, `pipeworx-mcp-weather-gc-ca` 41, `thx93-weather` changed all 3 tools when 0.1.6 → 1.2.1 (2026-10-23). Index: 122,664 records, 44,206 live (GET /stats, 2026-12-13).

Rejected:
- Generic "agent marketplace / search UI over Wellknown" — duplicates wellknown.network's own search page; no judgement added.
- Vertical chat agent (e.g. compliance Q&A) — FAQ discourages "general-purpose assistants or basic chatbots"; no real data source in 2h.
- Sandcovery/BoxLite execution demo — coupon + account setup risk with ~2h left.

Most promising untested lead: whether judges value a security/reliability gate for MCP configs over a more visible "agent does a task" demo.

## Idea A: MCP Preflight (trust check before your agent connects)

- User: a developer who just copied an `mcp.json` / Claude Desktop / Cursor config with 4–8 third-party MCP servers from a blog or README and is about to give their agent those tools.
- Problem: servers die silently and remote servers change their tool definitions after you approved them (rug pull); there is no quick way to see a server's track record before connecting.
- First-hand evidence: https://www.reddit.com/r/mcp/comments/1w9f4rq/one_of_my_mcp_servers_died_overnight_so_i_went/ and https://www.reddit.com/r/mcp/comments/1v5rn4v/how_are_you_dealing_with_mcp_tools_changing_their/ ; attack described at https://invariantlabs.ai/blog/mcp-security-notification-tool-poisoning-attacks
- Today they: connect and hope; read GitHub stars; or install a local scanner (mcp-scan) that only pins what they have already connected, from that moment on.
- Best alternative: mcp-scan / local lockfile tools — strong at local scanning and pinning, but need install and have no history from before you connected; wellknown.network record pages show raw data one server at a time.
- Reason to switch: paste the whole config, get one verdict per server in seconds, built on months of third-party observations (uptime, tool changes with names, auth/TLS changes), plus a live replacement for any server that fails — no install.
- Try-it moment: click "Try a sample config" (6 real servers incl. firecrawl and a dead one) → in <5 s a table shows Pass / Review / Block per server with reasons like "Changed its tools 36 times in 60 days" and "Unreachable for 9 days"; click "Find a replacement" → a live alternative with 100% 30-day uptime and a copy-ready config line.
- Core flow: 1) paste `mcp.json` or pick sample; 2) server resolves each entry to a Wellknown record (by URL/package/name); 3) pulls status + 30-day reliability + history; 4) rules engine scores and an LLM writes a one-line plain-English reason; 5) for Block/Review, `POST /resolve` suggests a live alternative; export a cleaned config. Same check exposed as an HTTP endpoint (and MCP tool `preflight_check`) so agents can call it before connecting.
- Feasibility: riskiest dependency is matching config entries to Wellknown records (URL/npm name → search). Verified search + status + history work with our key (120 req/min). Vite + Vercel serverless function; ~60 min build.
- Rubric fit: Track 02 (tool agents call) + Wellknown best-use (core flow is impossible without its observed history) + Human+Tech "Human+AI trust / meaningful oversight". Business value: supply-chain hygiene for agent teams (like `npm audit` for MCP).
- Kill criterion: if fewer than half of servers in a realistic config resolve to a Wellknown record with status/history, the verdicts are mostly "unknown" and the demo collapses.

## Idea B: Stack Scout (job description → verified MCP stack)

- User: an engineer starting a new agent ("triage support emails and file Linear tickets") who must pick which MCP servers to wire up.
- Problem: registries are full of dead or duplicate servers; picking means trial-and-error installs.
- First-hand evidence: https://www.reddit.com/r/mcp/comments/1xawbyv/1_in_9_servers_in_the_official_mcp_registry_is/ (registry audit finds a share of listed servers broken)
- Today they: browse awesome-lists and registries, install several, discard the ones that fail.
- Best alternative: wellknown.network search / `POST /resolve` itself, Smithery, awesome-mcp lists.
- Reason to switch: one sentence in, a ready-to-paste config out, each pick backed by observed uptime and tool count.
- Try-it moment: pick the sample job → LLM splits it into 3–4 capabilities → each shows the top live server with uptime and a "why this one" → copy config.
- Core flow: 1) describe job; 2) LLM decomposes into capabilities; 3) `POST /resolve` per capability with requireLive; 4) rank by reliability; 5) export config.
- Feasibility: easy (~45 min); LLM call + resolve.
- Rubric fit: Track 02 + Wellknown; originality weaker — close to Wellknown's own `/resolve`.
- Kill criterion: if `/resolve` results for common jobs are mostly irrelevant or unverified, the output looks random.

## Idea C: Failover Relay (MCP proxy that swaps a dead server for a live one)

- User: a team running an agent in production that depends on a third-party remote MCP server.
- Problem: when a remote server dies mid-run, the agent errors out and the job fails until a human edits config.
- First-hand evidence: https://www.reddit.com/r/mcp/comments/1w9f4rq/one_of_my_mcp_servers_died_overnight_so_i_went/
- Today they: get paged, find a replacement manually, redeploy.
- Best alternative: client-side retries; self-hosting the server.
- Reason to switch: automatic, evidence-based failover to a live server with the same capability.
- Try-it moment: demo agent calls a weather tool, primary is down, relay shows "switched to X (live, 100% 30-day)" and the answer still arrives.
- Core flow: 1) proxy receives tool call; 2) primary fails; 3) Wellknown resolve finds live equivalent with compatible tool; 4) relays call; 5) logs the swap.
- Feasibility: high risk — tool schemas differ across servers, live MCP client/proxy in 60 min is tight.
- Rubric fit: Track 02 + Wellknown; strong originality, weak demo reliability.
- Kill criterion: if two "equivalent" servers do not share a callable tool shape for the demo capability, failover cannot be shown honestly.

## Recommendation

- Decision: shortlist

Pending independent review (evaluation/idea-cross-check.md). Draft view: A leads — it uses the part of Wellknown nobody else has (observed history and tool-surface changes), has a 5-second visible payoff with real data, and folds B's best piece (resolve a live alternative) into its fix step. B is the safe fallback if record matching fails. C is the most original but cannot be shown reliably in the time left.
