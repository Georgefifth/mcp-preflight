#!/usr/bin/env bash
# Synthetic payload tests for guard_gates.sh. Not a live Kiro run: key names are assumed.
# Runs each case twice: with plain python3 (LF) and with a python3 wrapper that emits CRLF.
cd "$(dirname "$0")/../.." || exit 1
real=$(command -v python3)
tmp=$(mktemp -d); trap 'rm -rf "$tmp"' EXIT
cat > "$tmp/python3" <<WRAP
#!/usr/bin/env bash
"$real" "\$@" | sed 's/\$/\r/'
WRAP
chmod +x "$tmp/python3"
fail=0
check() { # mode expected path
  local mode=$1 want=$2 p=$3 payload got
  payload=$("$real" -c 'import json,sys;print(json.dumps({"tool_name":"fs_write","tool_input":{"path":sys.argv[1]}}))' "$p")
  if [ "$mode" = crlf ]; then got=$(printf '%s' "$payload" | PATH="$tmp:$PATH" bash scripts/hooks/guard_gates.sh 2>/dev/null; echo $?)
  else got=$(printf '%s' "$payload" | bash scripts/hooks/guard_gates.sh 2>/dev/null; echo $?); fi
  got=${got##*$'\n'}; got=${got: -1}
  if [ "$got" = "$want" ]; then echo "PASS $mode want=$want $p"; else echo "FAIL $mode want=$want got=$got $p"; fail=1; fi
}
for mode in lf crlf; do
  for p in 'scripts/gate.py' 'scripts\gate.py' '.\scripts\gate.py' './scripts/gate.py' \
    'E:\proj\kiroween-2026\scripts\gate.py' 'E:/proj/kiroween-2026/scripts/gate.py' \
    '/home/u/repo/scripts/audit_claims.py' 'scripts/hooks/_common.sh' 'scripts\hooks\_common.sh' \
    '.kiro/agents/evaluator.md' '.kiro\agents\evaluator.md' 'scripts\ui_lint.py' 'scripts\browser\probe.mjs' \
    'scripts/code_lint.py' 'scripts\precheck.py' 'scripts/promote_rule.py' 'scripts/visual_refine.py' 'scripts/select_mobbin_ref.py' 'scripts/browser/explore.mjs' \
    'rules/code/no-eval.yaml' 'rules\code\no-eval.yaml'; do
    check $mode 2 "$p"
  done
  for p in 'src/a.ts' 'apps/e/src/main.ts' 'apps\e\src\main.ts' 'STATE.md' 'evidence/rule-proposals/my-rule/rule.yaml'; do check $mode 0 "$p"; done
done
exit $fail
