#!/usr/bin/env bash
# Bring the gate and tooling scripts of a project up to date with the pipeline repo. HUMAN-RUN.
# The agent is blocked from editing these files on purpose, so a person updates them.
#
#   bash scripts/sync_from_pipeline.sh <path-to-pipeline-clone>            show what would change
#   bash scripts/sync_from_pipeline.sh <path-to-pipeline-clone> --apply    copy the files
#
# Run from the project root. Copies pipeline tooling and guidance; project files, config and
# evidence stay project-owned.
set -eu
SRC="${1:?usage: sync_from_pipeline.sh <pipeline-clone> [--apply]}"
APPLY="${2:-}"
[ -f "$SRC/scripts/gate.py" ] || { echo "$SRC does not look like the pipeline repo"; exit 1; }
FILES="scripts/gate.py scripts/audit_claims.py scripts/ui_lint.py scripts/code_lint.py scripts/precheck.py scripts/promote_rule.py scripts/visual_refine.py scripts/select_mobbin_ref.py scripts/browser/probe.mjs scripts/browser/explore.mjs scripts/browser/record.mjs
scripts/fresh_clone_test.sh scripts/doctor.sh scripts/devpost_intake.py scripts/devpost_search.py scripts/pick_direction.py
scripts/benchmark_ux.py scripts/review_stage.py AGENTS.md pipeline/stages/01-ideation.md pipeline/stages/02-spec.md pipeline/stages/03-slice.md pipeline/stages/04-build.md pipeline/stages/05-review.md pipeline/stages/06-demo.md
pipeline/templates/slice-review.json pipeline/templates/postmortem.md pipeline/templates/ux-benchmark.json
pipeline/profiles/vultr-opencode.json pipeline/variants/slice-comparison.md pipeline/variants/competitor-ux-benchmark.md .opencode/commands/hack-review.md
scripts/hooks/_common.sh scripts/hooks/guard_gates.sh scripts/hooks/stop_gate.sh scripts/hooks/fix_on_save.sh
scripts/hooks/session_start.sh scripts/hooks/test_guard_gates.sh"
# also sync skills, evaluator prompt, and code lint rules (overwrite when different)
for f in $(cd "$SRC" && find .opencode/skills .opencode/agents rules/code -type f 2>/dev/null | sort); do FILES="$FILES $f"; done
# seed files: copied only when missing, so the project's own edits are never overwritten
SEEDS=$(cd "$SRC" && find taste/mine kiroween-2026/design-targets -type f 2>/dev/null | sort)
changed=0
for f in $SEEDS; do
  if [ ! -e "$f" ]; then changed=$((changed+1)); echo "new (seed): $f"; if [ "$APPLY" = "--apply" ]; then mkdir -p "$(dirname "$f")"; cp "$SRC/$f" "$f"; fi; fi
done
for f in $FILES; do
  [ -f "$SRC/$f" ] || continue
  if [ ! -f "$f" ] || ! diff -q <(tr -d '\r' < "$SRC/$f") <(tr -d '\r' < "$f") >/dev/null; then
    changed=$((changed+1)); echo "differs: $f"
    if [ "$APPLY" = "--apply" ]; then mkdir -p "$(dirname "$f")"; cp "$SRC/$f" "$f"; fi
  fi
done
[ "$changed" -eq 0 ] && echo "up to date"
[ "$APPLY" = "--apply" ] && echo "Now run: bash scripts/install_kiro_port.sh   (regenerates .kiro/skills and .kiro/agents/evaluator.md from the updated sources)"
[ "$APPLY" = "--apply" ] || { [ "$changed" -gt 0 ] && echo "Nothing copied. Re-run with --apply to copy $changed file(s)."; }
chmod +x scripts/hooks/*.sh scripts/*.sh 2>/dev/null || true
