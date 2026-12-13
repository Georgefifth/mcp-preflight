# Four candidate ideas — Agent Stack 48

Constraints assumed: ~90 minutes of build by two coding agents, free-tier deploy (Vercel), no login, no upload of user data, 10-second instant demo. Judging: application of technology / presentation / business value / originality, 25% each. Measured Wellknown facts come from `evaluation/qoder/wellknown-probe.md` (probed today).

## Evidence themes found

- Tool sprawl degrades model choice: past ~30–60 tools the model picks worse; 680+ tools across 58 servers is a common end state. https://www.reddit.com/r/mcp/comments/1skpbwy/58_mcp_servers_680_tools_how_i_avoid_tool_sprawl/
- Tool calling is an M×N integration problem, and MCP does not solve discovery/standardization. https://news.ycombinator.com/item?id=47704729
- Agents fail by calling the wrong tool, for predictable description-quality reasons. https://labs.adaline.ai/p/ai-agent-tool-calling-failures and https://www.reddit.com/r/LangChain/comments/1vmbrto/what_happens_when_an_ai_agent_makes_the_wrong/
- MCP supply chain is a documented rug-pull surface: the *tool description returned at handshake* can change silently. https://arxiv.org/html/2509.24272v1 , https://blogs.jsmon.sh/supply-chain-attacks-on-ai-agents-securing-third-party-mcp-servers/ , OWASP AISVS C10.1 https://github.com/OWASP/AISVS/blob/main/1.0/research/chapters/C10-MCP-Security/C10-01-Component-Integrity.md
- Measured today: 1,619 "slack" MCP servers indexed; 145 unavailable, 463 unknown, 1,003 live. 122,664 records total, 533 claimed. Discovery is not the bottleneck anymore; verification is.
- Agents taking destructive real-world actions is a live fear, but the remedy is guardrails, not discovery. https://www.reddit.com/r/programming/comments/1m51vpw/vibecoding_ai_panicks_and_deletes_production/

---

## 1. Toolwatch — "which of the tools you depend on changed today?"

**Track:** Tools & Toolkits for AI Agents (secondary: Human+AI trust).
**User:** indie dev or platform engineer who has wired 5–30 third-party MCP servers into Claude Code/Cursor/their agent.
**Problem:** MCP servers change silently — tool descriptions, auth posture, TLS, whole tool surfaces. A rug-pull changes what the model sees at handshake; a benign version bump can break your agent the same way. Nobody watches *their* subset. Evidence: the rug-pull literature above plus a real Wellknown event (`pipeworx-mcp-stripe-connect`: `tool_surface_changed` 2026-12-13, tools `ask_pipeworx`, `ask_pipeworx_grounded` changed).
**Today's workaround:** pin a commit and hope, re-read changelogs, or find out when the agent misbehaves in production.
**Best existing alternative:** Wellknown's own per-server history page (raw events, one server at a time); GitHub Dependabot-style tools for packages, nothing for remote MCP surfaces. MCP Lock (GitHub Action) pins local manifests, not hosted servers.
**Why switch:** it monitors *your* list, translates raw events into a severity ("2 tools' descriptions changed — re-review"), and shows whether the server is still reachable and how reliable it has been. The index does the probing; we do the triage.
**10-second try-it moment:** page opens on a live "Changed in the last 48 hours" feed built from real index events. First card: server, exact tools added/changed/removed, before/after hash, reliability now, one plain verdict ("still live; 2 tools changed while version stayed 0.1.0 — verify intent"). One click expands the diff. Then "Watch this" pins it locally.
**Core flow:** (1) feed of real recent changes, ranked by severity; (2) open a change → diff + reliability + auth posture, each labelled observed vs declared; (3) "Watch" adds to a localStorage list; (4) return visit shows "N changes since you last looked"; (5) copy a one-line digest for a team channel.
**Wellknown use:** `feed.json` to bootstrap the universe, `/history` (tool_surface_changed, auth_posture_changed, tls_changed), `/status` (reliability, observations), `/agents/{id}` (declared vs observed). Deepest legitimate use of the API's unique data.
**90-minute feasibility:** Agent A — build-time snapshot script (feed → pick ~40 servers → `/history` + `/status` → `data.json`), Vercel route to revalidate a handful live. Agent B — UI (feed, diff card, watchlist in localStorage, empty state). High, if we pick demo records that have events (some have zero).
**Kill criterion:** if 30 minutes of scanning yields fewer than 8 real change events with named tools/fields, abandon and build idea 2.

## 2. Toolgate — "find a live tool for this job, and give me the config"

**Track:** Tools & Toolkits for AI Agents.
**User:** developer adding one capability to an agent ("send email", "query Postgres", "search Slack").
**Problem:** search returns thousands of near-duplicates with no signal about which are alive or callable. Measured today: 1,619 Slack MCP servers, 145 dead, 463 never verified. Evidence: r/mcp discovery/tool-sprawl threads and the HN M×N thread above.
**Today's workaround:** awesome-list + vibes + trial and error; copy config from a blog post; discover the endpoint is dead after wiring it.
**Best existing alternative:** Wellknown web search, Smithery, Glama, mcp.so — all list-centric; liveness is secondary or absent in the list view.
**Why switch:** one plain-language need in, a short ranked shortlist out, each item carrying observed liveness, 30-day reliability, auth posture ("reachable, needs sign-in") and a ready-to-paste client config.
**10-second try-it moment:** type "send transactional email" → three cards in ~1 s: Live / Reachable–needs sign-in / Stale, with p50 latency and "Copy config". No account.
**Core flow:** (1) type a need or pick a suggestion; (2) `/resolve` with `requireLive`; (3) show top 3 with status + reliability + auth; (4) expand one → capabilities with declared/observed provenance; (5) copy config for Claude Code/Cursor.
**Wellknown use:** `POST /resolve`, `/search` facets for the "N of M" line, `/status`, `/agents/{id}`.
**90-minute feasibility:** very high — one API route plus one screen. Two agents can do this comfortably.
**Kill criterion:** if we cannot render a valid config for the top 3 results within 20 minutes, drop config and ship a shortlist-only tool. If that is also just a table, kill.

## 3. ReadyCheck — a preflight check for an agent's existing tool stack

**Track:** Tools & Toolkits for AI Agents.
**User:** agent builder ten minutes before a demo, or a team lead before shipping.
**Problem:** agents fail because one of several configured servers is dead, has moved, or now demands OAuth. Measured: 16,854 endpoints in the index are known unavailable; 61k never verified. Evidence: wrong-tool/LangChain threads plus the failure-mode write-up above. This is the "it worked yesterday" class of failure.
**Today's workaround:** run the agent and watch it fail; or trust that a server that worked last week still works.
**Best existing alternative:** uptime monitors (need a URL, don't understand MCP handshake/auth), LangSmith-style evals (test your code, not third-party liveness).
**Why switch:** paste the MCP config you already have; get a go/no-go per server in seconds, with the reason and a fix hint; no account.
**10-second try-it moment:** a prefilled three-server config is already in the box. Click "Check" → three result cards: reachable / needs sign-in / unreachable, with last-observed time. One is red on purpose (real record), so the value is obvious.
**Core flow:** (1) paste config or pick sample; (2) map server names/URLs to index records; (3) fetch status/reliability/auth; (4) verdict per server + overall; (5) copy a shareable readiness summary.
**Wellknown use:** `/search` (URL/name match), `/agents/{id}/status`, `/agents/{id}`, record `observed` caveats.
**90-minute feasibility:** high for the happy path; the weak link is name→record mapping (search is fuzzy, several servers share a name). Prefilled sample hides this in the demo, but the "paste your own" claim must actually work or be cut.
**Kill criterion:** if fewer than half of 10 realistic config entries map to a record with a status, cut the paste feature and do not claim it.

## 4. RouteDesk — a support-reply agent that picks its tools at runtime

**Track:** Specialized AI Agents (Human+Tech: future of work).
**User:** solo SaaS founder or 1–5 person support team.
**Problem:** a vertical reply agent hardcodes email/help-center/billing integrations; when one breaks or a better one appears, the agent fails silently. Evidence: the wrong-tool and tool-sprawl threads are the same failure at a different layer; the "agent did the wrong action" threads show the blast radius.
**Today's workaround:** one closed all-in-one helpdesk AI, or manual copy-paste between tabs; integrations are static.
**Best existing alternative:** Intercom Fin / Zendesk AI — polished but closed, tool choice is not visible or user-controlled.
**Why switch:** the agent shows its work: which live tools it selected for this message, why, and what it would do if one is down. The human approves the send.
**10-second try-it moment:** paste a customer email (or click a sample) → in 8 s a draft reply plus a small "tools chosen" strip: email (live, 100% / 61 probes), help center (live), billing (stale 3 days — skipped). Approve / edit.
**Core flow:** (1) paste message; (2) classify intent + needed capabilities; (3) Wellknown resolve per capability, filter by observed liveness; (4) draft reply; (5) human approves; show a trace of choices.
**Wellknown use:** `POST /resolve` per capability, `/status` for the trace, facets to explain scarcity.
**90-minute feasibility:** low. Real sending needs OAuth to third-party services we don't control; a simulated send would violate the truth rule unless loudly labelled, which weakens the demo. The drafting part is easy; the "agent actually acts" part is the risk.
**Kill criterion:** if we cannot make at least one real, non-authenticated tool call (or a genuinely labelled dry run) within 20 minutes, cut to a pure "which tools would it use" planner — at which point it collapses into idea 2 and should be killed.

---

## Ranking

| # | Idea | Application | Presentation | Business | Originality | 90-min risk | Total |
|---|------|-------------|--------------|----------|-------------|-------------|-------|
| 1 | Toolwatch | 5 | 4 | 4 | 5 | medium | 18/20 |
| 2 | Toolgate | 4 | 5 | 4 | 2 | low | 15/20 |
| 3 | ReadyCheck | 4 | 4 | 5 | 3 | medium | 16/20 |
| 4 | RouteDesk | 3 | 4 | 4 | 3 | high | 14/20 |

(Scores are my judgement against the four 25% criteria; risk is not a judging criterion but decides what survives 90 minutes.)

**Build: Toolwatch.** It is the only idea whose core data — a real, named tool-surface diff with before/after — exists nowhere else I found, it exercises five Wellknown endpoints including the unique history/attestation surface, and it makes a defensible business claim (dependency monitoring for agent stacks) rather than "a nicer search box". The 10-second moment is real because the pipeworx Stripe event is real: two tool descriptions changed while the server version stayed 0.1.0.

**Main risk:** the feed depends on enough servers having recorded events. Mitigation: at build start, spend 10 minutes scanning ~40 records from `feed.json`; if fewer than 8 usable events, fall back to Toolgate (lowest risk, strongest instant demo). Do not fake events under any circumstance; if the feed is thin, say "sampled from N servers" and show the real count.

**If the human prefers the safer bet:** build Toolgate, and borrow Toolwatch's best card (one real change event) as a secondary panel so it still touches the unique data.
