# Wellknown API probe

Date: 2026-12-13 ~13:43 UTC. Method: read https://wellknown.network/docs/api, then 10 authenticated read calls (keyed, key not recorded here). All numbers below are real responses observed today, not estimates.

## Basics

- Base URL: `https://wellknown.network/api/v1`. JSON in/out, CORS enabled.
- Auth optional for reads: `Authorization: Bearer wk_live_…`. Keyed limit observed in headers: 120 req/min (anonymous docs say 30/min per IP). Headers `X-RateLimit-Limit/Remaining/Reset` are present.
- Errors: `{ "error": { "code", "message", "details?" } }`.
- Business model hooks visible: `payment-required` / `x-payment-response` headers (per-call payment planned), `POST /submit` (announce), `POST /receipts` (signed task receipts), daily Merkle attestations anchored in Sigstore Rekor.

## What is actually in the index (GET /stats, 2026-12-13T13:43Z)

```json
"index": {"agents": 122664, "sources": 150209, "endpoints": 137768,
          "probeableEndpoints": 69077, "claimed": 533, "capabilitiesInUse": 85},
"liveness": {"live": 44206, "recentlyObserved": 591, "unavailable": 16854,
             "unknown": 61013, "observations": 7130096}
```

So: ~138k endpoints, about half (61k) are `unknown` (never successfully probed), 16.9k are known unavailable, 44k live during the 7-day window. Only 533 records are owner-claimed. Every response carries `interpretation`, `facets` and per-result `signals` (lexical, capability, availability, verification, popularity, semantic). `facets` is very useful for honest "N of M" copy.

## GET /search — real call

`q=postgres database&protocol=mcp&status=live&limit=3` → 200 in ~0.45 s, `total: 1179`.

```json
"interpretation": {"capabilities":[{"slug":"data.database","confidence":0.825}],
                   "protocols":[],"languages":[],"keywords":"postgres database"}
"results":[{ "handle":"ai-waystation-postgres", "name":"postgres", "kind":"mcp_server",
  "status":"live", "primaryEndpointUrl":"https://waystation.ai/postgres/mcp",
  "protocols":["mcp"], "claimed":null, "description":null,
  "signals":{"lexical":0.795,"capability":0.825,"availability":1,
             "verification":0,"popularity":0,"semantic":0.682}}]
```

Notes: `description` was `null` in every search hit I saw; `summary` is available on some endpoints (e.g. resolve candidates, record.json), so plan to fetch the record or resolve rather than rely on search snippets. `total` + `facets` are reliable.

`q=slack&protocol=mcp` (no status filter) → `total: 1619`, facets:

```json
"status": {"live":1003, "recently_observed":8, "unavailable":145, "unknown":463}
```

This is the strongest demo number we measured: 1,619 Slack MCP servers indexed, 145 known dead, 463 never verified. Top 5 results were five different servers all named some variant of "slack", all `claimed:false` — discovery is genuinely ambiguous.

## POST /resolve — real call

`{"need":"send a transactional email","requireLive":true,"limit":3}` → 200 in ~0.54 s.

```json
"recommendation": {"agent":"eusend","id":"ag_uxv4yz8ma42b",
  "endpoint":"https://mcp.eusend.dev/mcp","confidence":"observed",
  "basis":"Highest-ranked candidate with a successful liveness check in the last 24 hours."},
"relaxedConstraints": [],
"candidates":[{"handle":"eusend","kind":"mcp_server","status":"live",
  "statusReason":"Responded 8h ago.","lastObservedOkAt":"2026-12-13T05:29:41Z",
  "claimVerified":false,
  "capabilities":[{"slug":"productivity.email","confidence":1,"provenance":"declared"}]}]
```

`confidence` is `observed` only if a liveness check answered in the last 24 h, otherwise `unverified` with a reason in `basis`. When nothing matches, constraints are relaxed and reported in `relaxedConstraints`. This is the single most product-ready endpoint: one call turns a plain need into a ranked, liveness-ranked shortlist.

## GET /agents/{id} — declared vs observed

Record keys: `declared, derived, observed, verification, provenance, links, ard`. The `observed` block includes the honest caveat that matters for copy:

```json
"observed": {"status":"live","statusReason":"Responded 8h ago.",
  "reliability30d":{"probes":61,"successRate":1,"p50Ms":12,"basis":"auth_boundary",
    "measures":{"availability":"authentication boundary reached",
                "latency":"time to authentication response",
                "tools":"not measured — authentication required"}}}
```

Important nuance: "live" can mean *the auth boundary answered 401*, not *the tool works*. The raw observation was `{"kind":"mcp_initialize","ok":true,"httpStatus":401,"detail":{"authRequired":true,...}}`. Any copy must say "reachable" / "reachable, needs sign-in", not "working".

## GET /agents/{id}/status and /history — the differentiated data

`/status` returns: `status`, `statusReason`, `lastOkAt`, `reliability` (30-day window, per-day probe counts, ok counts, p50/p95), `receipts` counts, 20 latest `observations`, `endpoints` (auth posture, TLS), `toolSurface` (content hash over `tools/list`, **null when auth is required**), and 10 recent events.

`/history` is an append-only ledger of 11 event kinds:
`status_changed, tool_surface_observed, tool_surface_changed, endpoint_added, ownership_changed, ownership_contested, auth_posture_changed, tls_changed, hidden_text_changed, record_split, split_from`.

A real `tool_surface_changed` event I captured (server `pipeworx-mcp-stripe-connect`, 2026-12-13T01:26Z):

```json
"before": {"hash":"688e2ab0…","toolCount":11,"serverVersion":"0.1.0"},
"after":  {"hash":"9c816393…","added":[],"changed":["ask_pipeworx","ask_pipeworx_grounded"],
           "removed":[],"toolCount":11,"serverVersion":"0.1.0"},
"observationId":"ob_7q6zs7244hjp"
```

`auth_posture_changed` events carry OAuth conformance detail (PKCE S256, RFC 8414/9728, DCR, DPoP). `tls_changed` is also recorded. This is a tool-surface *history* — something no other directory I checked exposes. It is the basis for a change-monitoring product.

## GET /agents/{id}/tools

Returns the last successful `tools/list` surface: names, descriptions, schemas, annotations, plus every prior surface hash with first/last seen. `current` is `null` when the server requires auth (as with eusend). The API explicitly labels tool text as untrusted third-party content.

## Other endpoints

- `GET /capabilities`: 103 taxonomy nodes, top-level domains include content, code, media, documents, data, dev, productivity, commerce, communication, knowledge, infra, analytics, research, security.
- `GET /agents/feed.json`: JSON Feed of recently added/updated records with inline `_wellknown` block (handle, status, record/api URLs). Good bootstrap for "what changed today" lists without spending a search call per item.
- `POST /submit`, `POST /receipts`, `GET /attestations/daily/{day}`: real, documented, but out of scope for a 90-minute build.

## What this makes easy in 90 minutes

1. Need → ranked live shortlist (`/resolve`, one call, ~0.5 s).
2. Liveness + reliability + auth posture for any shortlisted server (`/status`).
3. Real "what changed" feed (`feed.json` + `/history`), including named tools added/removed/changed.
4. Honest evidence trail for every claim (`observations`, `provenance`, Merkle attestation).

## Limits to respect in the demo

- `search` descriptions can be null; use `resolve`/record for summaries.
- `claimed` is false or null for almost everything (533 claimed of 122k); never imply a badge means trustworthy.
- `live` may mean auth boundary only. Copy must distinguish "reachable" from "usable".
- 61k endpoints are `unknown`. Never present unknown as dead.
- History is only as rich as Wellknown's probes; some servers have 0 events (2 of 3 Stripe variants I checked). Pick demo records that actually have events.
- Rate limit 120/min keyed: precompute a JSON snapshot at build time and refresh a small subset at request time; don't fan out 40 history calls per page view.
