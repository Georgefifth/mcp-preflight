#!/usr/bin/env python3
"""Hybrid deterministic code lint: zero-dependency baseline checks + local Semgrep AST rules.

    python3 scripts/code_lint.py [--root path] [--rules path] [--require-semgrep] [--json]

Exit codes:
    0   no FAIL findings (WARN findings allowed)
    1   at least one FAIL finding in product code
    2   blocked (e.g. --require-semgrep / config require_semgrep is set but semgrep failed/missing)

Standard library only.
"""
import argparse
import json
import os
import re
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
DEFAULT_RULES = os.path.normpath(os.path.join(HERE, "..", "rules", "code"))

SKIP_DIRS = {
    "node_modules", ".git", "dist", "build", ".next", ".nuxt", "target",
    "coverage", "__pycache__", ".venv", "venv", ".pytest_cache", ".mypy_cache",
    "evidence", "submission", "docs", "demo", "taste", "design", "project",
    "contracts", "evaluation", "pipeline", "scripts", "rules", ".opencode",
    ".kiro", "kiro", "trials",
}
SKIP_FILES = {"package-lock.json", "pnpm-lock.yaml", "yarn.lock", "bun.lockb"}
CODE_EXTS = {".js", ".jsx", ".ts", ".tsx", ".mjs", ".cjs", ".vue", ".svelte", ".py"}
TEXT_EXTS = CODE_EXTS | {".html", ".css", ".scss", ".json", ".yaml", ".yml", ".sh", ".env", ".toml"}

SECRET_PATTERNS = (
    ("secret-openai-key", re.compile(r"\bsk-[A-Za-z0-9_-]{20,}\b")),
    ("secret-github-token", re.compile(r"\b(?:ghp_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{30,})\b")),
    ("secret-aws-key", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
    ("secret-google-api-key", re.compile(r"\bAIza[0-9A-Za-z_-]{35}\b")),
    ("secret-private-key", re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH |DSA )?PRIVATE KEY-----")),
)

ENV_TRACKED_RE = re.compile(r"(^|/)\.env(\..+)?$")
ENV_SAFE_NAMES = {".env.example", ".env.sample", ".env.template"}

SUPPRESSION_RE = re.compile(
    r"(?:nosemgrep|eslint-disable(?:-next-line|-line)?|@ts-ignore|@ts-nocheck|#\s*type:\s*ignore)\b"
)
TODO_CORE_RE = re.compile(r"\bTODO\(core\)")
STUB_JS_RE = re.compile(r"""throw\s+new\s+Error\(\s*['"`]\s*(?:not\s+implemented|todo\b)""", re.I)
STUB_PY_RE = re.compile(r"\braise\s+NotImplementedError\b")
DYN_JS_RE = re.compile(r"\b(?:eval\s*\(|new\s+Function\s*\()")
DYN_PY_RE = re.compile(r"\b(?:eval|exec)\s*\(")

MAX_FILE_LINES = 500
CHUNK_SIZE = 150


def read_text(path):
    try:
        with open(path, encoding="utf-8", errors="ignore") as f:
            return f.read()
    except OSError:
        return ""


def load_config(root):
    cfg_path = os.path.join(root, "project", "config.json")
    if not os.path.exists(cfg_path):
        return {}
    try:
        return json.loads(read_text(cfg_path) or "{}")
    except json.JSONDecodeError:
        return {}


def is_skipped_file(name):
    if name in SKIP_FILES:
        return True
    if name.endswith((".min.js", ".min.css", ".d.ts")):
        return True
    return False


def collect_files(root, app_dir):
    base = os.path.normpath(os.path.join(root, app_dir or "."))
    if not os.path.isdir(base):
        return [], []
    code_files, text_files = [], []
    for dirpath, dirnames, filenames in os.walk(base):
        dirnames[:] = sorted(d for d in dirnames if d not in SKIP_DIRS and not d.startswith(".vite"))
        for fname in sorted(filenames):
            if is_skipped_file(fname):
                continue
            full = os.path.join(dirpath, fname)
            try:
                if os.path.getsize(full) >= 400_000:
                    continue
            except OSError:
                continue
            ext = os.path.splitext(fname)[1].lower()
            is_env = fname == ".env" or fname.startswith(".env.")
            if ext in CODE_EXTS:
                code_files.append(full)
                text_files.append(full)
            elif ext in TEXT_EXTS or is_env:
                text_files.append(full)
    return code_files, text_files


def check_tracked_env(root, fails):
    # Only check git-tracked files when root itself is a git repo/worktree.
    if not os.path.exists(os.path.join(root, ".git")):
        return
    try:
        res = subprocess.run(
            ["git", "-C", root, "ls-files"],
            capture_output=True, text=True, timeout=15, check=False,
        )
    except (OSError, subprocess.TimeoutExpired):
        return
    if res.returncode != 0:
        return
    for rel in res.stdout.splitlines():
        rel = rel.strip()
        if not rel:
            continue
        base = os.path.basename(rel)
        if ENV_TRACKED_RE.search(rel) and base not in ENV_SAFE_NAMES:
            fails.append({
                "rule": "tracked-env-file",
                "file": rel,
                "line": 1,
                "message": f"Sensitive environment file '{rel}' is tracked by git. Remove from index and ignore it.",
            })


def scan_python_baseline(root, code_files, text_files, fails, warns, run_fallback_patterns):
    check_tracked_env(root, fails)

    for full in text_files:
        rel = os.path.relpath(full, root)
        txt = read_text(full)
        if not txt:
            continue
        for lineno, line in enumerate(txt.splitlines(), 1):
            for rule_id, pat in SECRET_PATTERNS:
                if pat.search(line):
                    fails.append({
                        "rule": rule_id,
                        "file": rel,
                        "line": lineno,
                        "message": f"Possible hardcoded credential detected ({rule_id}). Move secrets to runtime env vars.",
                    })

    for full in code_files:
        rel = os.path.relpath(full, root)
        ext = os.path.splitext(full)[1].lower()
        txt = read_text(full)
        if not txt:
            continue
        lines = txt.splitlines()
        if len(lines) > MAX_FILE_LINES:
            warns.append({
                "rule": "large-source-file",
                "file": rel,
                "line": 1,
                "message": f"Source file has {len(lines)} lines (> {MAX_FILE_LINES}); consider splitting responsibilities.",
            })
        for lineno, line in enumerate(lines, 1):
            if SUPPRESSION_RE.search(line):
                warns.append({
                    "rule": "lint-suppression-comment",
                    "file": rel,
                    "line": lineno,
                    "message": f"Lint/type suppression comment present for audit: {line.strip()[:80]}",
                })
            if TODO_CORE_RE.search(line):
                fails.append({
                    "rule": "todo-core-marker",
                    "file": rel,
                    "line": lineno,
                    "message": "Unfinished TODO(core) marker in product source.",
                })
            if run_fallback_patterns:
                if ext == ".py":
                    if STUB_PY_RE.search(line):
                        fails.append({
                            "rule": "no-unimplemented-stub-py",
                            "file": rel,
                            "line": lineno,
                            "message": "NotImplementedError stub found in core code.",
                        })
                    if DYN_PY_RE.search(line):
                        fails.append({
                            "rule": "no-eval-or-dynamic-code-py",
                            "file": rel,
                            "line": lineno,
                            "message": "Avoid dynamic code execution (eval / exec).",
                        })
                else:
                    if STUB_JS_RE.search(line):
                        fails.append({
                            "rule": "no-unimplemented-stub-js",
                            "file": rel,
                            "line": lineno,
                            "message": "Unimplemented stub Error found in core code.",
                        })
                    if DYN_JS_RE.search(line):
                        fails.append({
                            "rule": "no-eval-or-dynamic-code-js",
                            "file": rel,
                            "line": lineno,
                            "message": "Avoid dynamic code execution (eval / new Function).",
                        })


def resolve_semgrep_bin():
    if "SEMGREP_BIN" in os.environ:
        val = os.environ["SEMGREP_BIN"].strip()
        if not val:
            return None
        return shutil.which(val) if os.sep not in val else (val if os.path.isfile(val) else None)
    return shutil.which("semgrep")


def resolve_rules_dir(root, explicit_rules):
    if explicit_rules:
        return os.path.abspath(explicit_rules)
    local = os.path.join(root, "rules", "code")
    if os.path.isdir(local):
        return local
    return DEFAULT_RULES


def run_semgrep(root, rules_dir, code_files, require_semgrep, fails, warns):
    semgrep_bin = resolve_semgrep_bin()
    if not semgrep_bin:
        if require_semgrep:
            return "blocked", "semgrep is required but not installed on PATH."
        warns.append({
            "rule": "semgrep-unavailable",
            "file": ".",
            "line": 0,
            "message": "semgrep unavailable; ran Python baseline checks only.",
        })
        return "unavailable", ""

    if not os.path.isdir(rules_dir):
        if require_semgrep:
            return "blocked", f"Semgrep rules directory not found: {rules_dir}"
        warns.append({
            "rule": "semgrep-rules-missing",
            "file": ".",
            "line": 0,
            "message": f"No Semgrep rules directory at {rules_dir}; ran Python baseline checks only.",
        })
        return "unavailable", ""

    yaml_files = [f for f in os.listdir(rules_dir) if f.endswith((".yaml", ".yml"))]
    if not yaml_files:
        return "skipped_no_rules", ""

    if not code_files:
        return "skipped_no_files", ""

    for i in range(0, len(code_files), CHUNK_SIZE):
        chunk = code_files[i : i + CHUNK_SIZE]
        cmd = [
            semgrep_bin, "scan",
            "--config", rules_dir,
            "--metrics=off",
            "--disable-version-check",
            "--json", "--quiet",
            *chunk,
        ]
        try:
            res = subprocess.run(cmd, cwd=root, capture_output=True, text=True, timeout=90, check=False)
        except (OSError, subprocess.TimeoutExpired) as exc:
            msg = f"semgrep execution failed: {exc}"
            if require_semgrep:
                return "blocked", msg
            warns.append({"rule": "semgrep-error", "file": ".", "line": 0, "message": msg + " (fell back to Python baseline)."})
            return "error", msg

        if res.returncode not in (0, 1):
            detail = (res.stderr or res.stdout).strip()[-400:]
            msg = f"semgrep exited {res.returncode}: {detail}"
            if require_semgrep:
                return "blocked", msg
            warns.append({"rule": "semgrep-error", "file": ".", "line": 0, "message": msg})
            return "error", msg

        try:
            payload = json.loads(res.stdout or "{}")
        except json.JSONDecodeError as exc:
            msg = f"semgrep returned invalid JSON: {exc}"
            if require_semgrep:
                return "blocked", msg
            warns.append({"rule": "semgrep-error", "file": ".", "line": 0, "message": msg})
            return "error", msg

        for err in payload.get("errors", []):
            level = str(err.get("level", "")).lower()
            if level == "error":
                msg = err.get("message") or str(err)
                if require_semgrep:
                    return "blocked", f"semgrep error: {msg}"
                warns.append({"rule": "semgrep-error", "file": ".", "line": 0, "message": str(msg)})

        for hit in payload.get("results", []):
            sev = str(hit.get("extra", {}).get("severity", "WARNING")).upper()
            rule_id = str(hit.get("check_id", "")).split(".")[-1]
            path = os.path.relpath(os.path.abspath(os.path.join(root, hit.get("path", ""))), root)
            line = int((hit.get("start") or {}).get("line") or 0)
            message = " ".join(str(hit.get("extra", {}).get("message", "")).split())
            entry = {"rule": rule_id, "file": path, "line": line, "message": message}
            if sev == "ERROR":
                fails.append(entry)
            else:
                warns.append(entry)

    return "ran", ""


def lint_project(root, rules_dir=None, require_semgrep=False):
    root = os.path.abspath(root)
    cfg = load_config(root)
    app_dir = cfg.get("app_dir", ".")
    req_semgrep = bool(require_semgrep or cfg.get("require_semgrep", False))
    rules_path = resolve_rules_dir(root, rules_dir)
    code_files, text_files = collect_files(root, app_dir)

    fails, warns = [], []
    semgrep_status, blocked_reason = run_semgrep(root, rules_path, code_files, req_semgrep, fails, warns)
    if semgrep_status == "blocked":
        return {
            "status": "blocked",
            "exit": 2,
            "semgrep_status": semgrep_status,
            "reason": blocked_reason,
            "scanned_code_files": len(code_files),
            "fails": fails,
            "warns": warns,
        }

    run_fallback = semgrep_status in ("unavailable", "error", "skipped_no_rules")
    scan_python_baseline(root, code_files, text_files, fails, warns, run_fallback)

    exit_code = 1 if fails else 0
    return {
        "status": "fail" if fails else "ok",
        "exit": exit_code,
        "semgrep_status": semgrep_status,
        "scanned_code_files": len(code_files),
        "fails": fails,
        "warns": warns,
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description="Hybrid deterministic code lint.")
    parser.add_argument("--root", default=os.getcwd(), help="Project root directory")
    parser.add_argument("--rules", default=None, help="Directory of Semgrep YAML rules")
    parser.add_argument("--require-semgrep", action="store_true", help="Exit 2 (blocked) if semgrep cannot run")
    parser.add_argument("--json", action="store_true", help="Print JSON output")
    args = parser.parse_args(argv)

    result = lint_project(args.root, rules_dir=args.rules, require_semgrep=args.require_semgrep)
    if args.json:
        print(json.dumps(result, indent=2))
        return result["exit"]

    if result["exit"] == 2:
        print(f"BLOCKED {result.get('reason', 'semgrep blocked')}")
        print("\nCODE LINT BLOCKED")
        return 2

    for w in result["warns"]:
        loc = f"{w['file']}:{w['line']}" if w["line"] else w["file"]
        print(f"WARN [{w['rule']}] {loc} - {w['message']}")
    for f in result["fails"]:
        loc = f"{f['file']}:{f['line']}" if f["line"] else f["file"]
        print(f"FAIL [{f['rule']}] {loc} - {f['message']}")

    if result["fails"]:
        print(f"\nCODE LINT FAILED ({len(result['fails'])} fail, {len(result['warns'])} warn; semgrep={result['semgrep_status']})")
    else:
        print(f"CODE LINT OK ({len(result['warns'])} warnings; scanned={result['scanned_code_files']} files; semgrep={result['semgrep_status']})")
    return result["exit"]


if __name__ == "__main__":
    sys.exit(main())
