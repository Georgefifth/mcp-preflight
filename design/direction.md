# Design direction: MCP Preflight

Chosen with `python3 scripts/pick_direction.py`, then adapted. Record the base id: civic-ledger.

## Direction
Civic Ledger — light, sober, editorial, and authoritative. A first-time visitor sees an investigative preflight ledger on warm newsprint paper with a clear red primary action and zero decorative clutter, communicating that third-party tool trust is serious engineering hygiene.

## Palette
- Canvas / Surface (warm newsprint paper): `#FAF8F3` — main page background (`--bg-canvas`); never use dark navy or pure `#000000` backgrounds.
- Card / Ledger Surface: `#FFFFFF` — config input box, audit table rows, and evidence drawers (`--bg-surface`).
- Ink / Primary Text: `#111111` — all headings, server names, and verdict copy (`--text-primary`).
- Muted Text: `#57534E` — secondary timestamps, helper captions, and "Not indexed" labels (`--text-muted`).
- Accent (primary action & Block verdict stamp): `#D7261E` — exclusively for the `Run preflight check` button, `Block` stamp, and failed reliability days (`--accent-primary`).
- Secondary (observed provenance & links): `#2B4A6F` — Wellknown source badges, `Inspect evidence` actions, and external record links (`--accent-secondary`).
- Highlight / Review tint: `#F3E3A1` — subtle highlight behind `Review` verdict badges (`--status-review-bg`).
- Pass green: `#166534` — `Pass` verdict badges and healthy probe days (`--status-pass`).
- Hairline rule: `#CFCABD` — crisp 1px borders dividing rows and columns (`--border-subtle`).

## Fonts
- Display: `Newsreader` (serif editorial masthead and large tabular summary counts).
- Text: `Libre Franklin` (clean legible sans-serif for verdicts, table headers, buttons, and plain-English explanations).
- Data (JSON config, tool names, hashes, and endpoint URLs only): `JetBrains Mono`.
Size scale: body 16px (`1rem`), secondary labels 14px, minimum label 12px. Line height 1.5 for body prose.

## Layout archetype
Single-column ruled ledger (`max-width: 1080px`, centered) divided by hairline rules rather than floating shadows. Top masthead holds the title (`MCP Preflight`), a Wellknown provenance pill, and an `Agent MCP / API` button. Directly below sits the compact `mcp.json` editor with sample selector pills and the single `#D7261E` primary button (`Run preflight check`), keeping the editor and first verdict summary visible above the fold. Results place the verdict filter tabs with large tabular numerals (`All`, `Block`, `Review`, `Pass`, `Not indexed`) and `Export cleaned mcp.json` right above a dense, expandable audit table where each row shows verdict stamp, honest status, 30-day daily reliability bars, plain-English reason, and one right-aligned action.

## Signature element
Each server row embeds a 30-day daily probe bar strip (`incident.io` style, hairline vertical bars colored only on failed days) paired with an ink-and-crimson editorial verdict stamp and expandable verbatim Wellknown `tool_surface_changed` diff showing exact changed tool names and version bumps.

## Why this fits the user
Developers auditing an `mcp.json` file before wiring third-party servers into Claude Desktop, Cursor, or an autonomous agent want trustworthy, scannable facts in daylight—not neon cyber aesthetics. Warm paper `#FAF8F3`, crisp 1px rules, and plain-English verdicts reduce visual fatigue and immediately distinguish observed facts from publisher claims.

## What this is not
- Dark cyber/terminal aesthetic (`#0B0F17` with neon cyan glows) — looks like a generic AI template and hides hairline structural hierarchy.
- Multi-widget SaaS grid with floating rounded cards and equal-weight metric tiles — scatters attention away from the single paste-audit-swap workflow.

## References
Real products studied (captures in `design/references/`):
- `supabase-security-advisor.jpg`: Errors / Warnings / Info filter tabs with counts above the table and explicit provenance note ("Observed by Wellknown").
- `semrush-site-audit.jpg`: Issue row sentence leading with concrete counts ("36 tool changes") plus inline action link and header export button.
- `incidentio-status.jpg`: Thin 30-day vertical uptime bars with color reserved for anomalies.
