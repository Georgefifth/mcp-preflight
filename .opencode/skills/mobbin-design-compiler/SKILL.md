---
name: mobbin-design-compiler
description: Collect 3 Mobbin MCP candidates, run multi-VLM selection (select_mobbin_ref.py) to lock 1 primary skeleton, and compile design/tokens.css, design/direction.md, and design/ux-contract.md in Stage 2. Must run on a vision-capable model.
---

# Mobbin Design Compiler

Turn real commercial UI patterns from **Mobbin MCP** into concrete, deterministic code artifacts (`design/tokens.css` + `design/references/mobbin-notes.md`) so downstream builders do not invent layouts or styles from scratch.

## Prerequisites & model rule

1. **Run BEFORE freezing `direction.md`, `ux-contract.md`, and `contracts/slice.md`.** CSS polish in Stage 3 cannot rescue a clunky survey-form UX frozen in Stage 2. Use the locked Mobbin reference to shape the actual interaction model and layout architecture (e.g., grouping/categorization, tactile inline controls instead of repeating three verbose buttons on every row, and placing primary desktop CTAs in a sticky rail/header rather than a viewport-clipping bottom bar).
2. **Vision-capable model only.** This skill requires seeing Mobbin reference screenshots. Run Stage 2 design compilation on any vision-capable OpenCode model (e.g., `vultr/mimo-v2.6-pro`, `vultr/glm-5.3`, or your configured provider's vision model), never a text-only builder.
3. **Never average 10 references.** Lock **1 primary reference** (closest core screen/flow) and **at most 1 secondary reference** (layout or empty/result state). Mixing many styles produces generic cards.
4. **Keep third-party screenshots private.** Store downloaded Mobbin captures under `design/references/` (gitignored) for local compilation and visual diffing only. Note that Mobbin's CDN may serve WebP bytes even under a `.png` filename; `scripts/visual_refine.py` converts WebP/JPEG automatically when `ffmpeg` is available. Never commit third-party screenshots to public repositories or Devpost galleries, and never copy brand names, logos, copy, or illustrations.

## Compilation workflow

1. **Check the user's collections first & collect 3 candidates.** Call Mobbin MCP `list_collections` and `get_collection_contents` to see curated web/app references, then use `search_screens` / `search_flows` / `search_sections` (Web platform for web apps) to gather **3 distinct commercial candidates** saved locally as `design/references/cand-1.png`, `design/references/cand-2.png`, `design/references/cand-3.png`.
2. **Multi-VLM extraction & 1-skeleton lock.** Run:
   ```bash
   python3 scripts/select_mobbin_ref.py --root . --ref design/references/cand-1.png --ref design/references/cand-2.png --ref design/references/cand-3.png
   ```
   Multiple independent Vultr VLMs extract usable strengths per candidate and vote on **1 Primary Skeleton** (`design/references/mobbin-primary.png`) plus **at most 1 concrete interaction/state detail** (`design/references/mobbin-secondary.png`), writing `design/references/mobbin-selection.md`. Never Frankenstein-mix 3 layouts or palettes.
3. **Extract structural anatomy (`design/references/mobbin-notes.md`).** From the locked winner (+ optional single borrowed detail), record concrete, measurable observations:
   - Viewport & grid structure (e.g., `max-width: 1080px`, `320px 1fr` two-column workbench, sticky summary rail vs scrollable list).
   - Type hierarchy (exact display/body/meta ratio, weight contrast, tracking — avoid generic AI defaults).
   - Control affordances (segmented controls, inline hairlines vs heavy boxed cards, clear selected/hover/focus states, quiet destructive/secondary actions).
   - Empty, loading, and error states.
5. **Compile `design/tokens.css`.** Translate the chosen direction and Mobbin reference into executable CSS custom properties inside `:root`:
   - Required tokens (enforced by `scripts/ui_lint.py`):
     `--bg-canvas`, `--bg-surface`, `--border-subtle`, `--text-primary`, `--text-muted`, `--accent-primary`, `--font-display`, `--font-body`, `--radius-md`
   - Recommended full token set:
     `--accent-primary-ink`, `--status-success`, `--status-danger`, `--space-1` (`4px`) through `--space-6` (`32px`/`48px`), `--radius-sm`, `--radius-lg`, `--shadow-sm`.
6. **Align `design/direction.md`, `design/ux-contract.md`, and component primitives.**
   - Write `design/direction.md`'s `Layout archetype`, palette hexes, and fonts directly from the locked Mobbin reference and `design/tokens.css` so Stage 2 docs and Stage 3 visual review never contradict each other.
   - When using React/Tailwind or component libraries, bind primitives (such as `shadcn/ui`, Radix, or a custom segmented control) directly to the CSS variables in `design/tokens.css` rather than hand-coding ad-hoc inline colors or boxed card boilerplate.
