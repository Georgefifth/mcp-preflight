# Stage 2: Spec, design direction, contract

Goal: decide what "good" means before building. The contract written here is what the independent evaluator will grade against. Load skills `design-direction` and `customer-clarity`.

## Do

1. **Spec.** Write `project/spec.md` (template: `pipeline/templates/spec.md`): user stories with acceptance, architecture, data, risks, and the stack. Choose boring tech a judge can run. Rules for the stack:
   - Anything the judge must open works from a public URL with no login, no API key and no install.
   - `npm install && npm run dev` (or the equivalent) works on a clean machine.
   - No hosted service on the critical path that depends on free credits or a quota that could run out during judging. If you use a hosted backend, say why it is needed and record a fallback.
   - Decide `processes_user_input` in `project/config.json`. If true, gate 5 will demand real-input fixtures.
   - Fill the spec's Product value section. Use the research to identify the current workflow and write a representative product-use case separate from the instant demo. Decide the smallest capabilities needed for a real user to get the promised result, how to compare with their current workflow, and what outcome would disprove the advantage. If value depends on returning or reusing the result, include that second action.
2. **Design direction.** First, read `taste/mine/mine.md`. If it has fewer than three references with a "Likes:" note, stop and ask the human for three screenshots or URLs of products they find beautiful (the gate checks this). The references outrank the library.
   - Read `python3 scripts/benchmark_ux.py history` for prior attempts and apply any lesson that fits this product's task. Keep untested transfer ideas provisional.
   - Run `python3 scripts/pick_direction.py --domain "<product domain words>" --seed <project-name>`.
   - Choose one of the three. Adapt it; do not paste it. If you choose a dark direction you must write `## Why dark`.
   - Find 2 to 3 real products that solve a similar problem or have a layout you want to borrow from (or when Mobbin MCP is connected, load `mobbin-design-compiler` BEFORE writing `design/direction.md` and `design/ux-contract.md` to collect 3 Mobbin candidates, run `python3 scripts/select_mobbin_ref.py` across multiple Vultr VLMs to lock 1 primary skeleton + at most 1 borrowed interaction detail into gitignored `design/references/`, and compile `design/tokens.css`). Let the locked reference shape the layout archetype and interaction model so `direction.md`, `ux-contract.md`, and `tokens.css` stay aligned.
   - Write `design/direction.md` from the template matching the compiled tokens and reference layout. For the first and result states on desktop and mobile, record what should draw attention first, what should fit without scrolling, and which secondary actions should stay quiet. Check that each state's visual priority matches the task in the UX contract. Run `python3 scripts/ui_lint.py --design-only` until it passes.
   - Record the direction: `python3 scripts/pick_direction.py --record <id>`.
3. **UX contract.** Write `design/ux-contract.md`: screens with one primary action each, the first 30 seconds, the plain-language glossary, every state (empty, loading, success, error, bad input), 390px layout, the stranger test.
4. **Slice contract.** Write `contracts/slice.md` from `pipeline/templates/contract.md`. Cover the instant demo, the representative product-use case and one error path. Use at least six Given/When/Then checks. Keep capabilities necessary for the promised payoff in scope even if the example works without them.
5. **Review the contract.** Run `/hack-review contract slice`. The evaluator checks testability, UX coverage and whether the proposed slice can deliver the promised value in the representative case. Gate 2 requires its product-value verdict for the current brief, spec, design and contracts. Fix or narrow unsupported promises, then re-review before building.
6. **Sponsor tool plan.** If `sponsor_tech` is not empty, write the plan section of `project/sponsor-usage.md`: which features you will use, where, and what each will change. Use them for real work (specs for contracts, hooks for gates, steering for design rules), not as decoration.
7. **Config.** Fill `install`, `build`, `test`, `start`, `local_url`, `app_dir`, and `quality_commands` (stack-appropriate type/lint commands such as `npx tsc --noEmit`, `eslint`, or `ruff check`) in `project/config.json`.
8. **Pitch draft.** Put the user's situation, the first product action, and the visible result in `project/pitch.md`. Keep claims provisional until the flow runs. Lead with a short problem statement and show the product early.

## Gate
`python3 scripts/gate.py 2`

## Stop if
The evaluator rejects the contract twice for the same reason. Report the disagreement to the human.
