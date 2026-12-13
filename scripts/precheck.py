#!/usr/bin/env python3
"""Unified local deterministic precheck before LLM review or stage gate approval.

    python3 scripts/precheck.py [--root path] [--url url] [--explore]
                                [--skip-ui-lint] [--skip-build] [--skip-test]
                                [--extra-cmd cmd ...] [--require-semgrep] [--json]

Exit codes:
    0   all executed checks passed
    1   at least one product check failed
    2   blocked (invalid arguments or missing/broken verification tool)

Standard library only.
"""
import argparse
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import code_lint  # noqa: E402


def _run_cmd(cmd, cwd, timeout=600, shell=True):
    try:
        res = subprocess.run(
            cmd,
            shell=shell,
            cwd=cwd,
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
        )
        out = (res.stdout + ("\n" + res.stderr if res.stderr else "")).strip()
        return res.returncode, out[-2000:]
    except subprocess.TimeoutExpired:
        return 124, f"timed out after {timeout}s"
    except OSError as exc:
        return 127, str(exc)


def run_precheck(
    root,
    url="",
    skip_ui_lint=False,
    skip_build=False,
    skip_test=False,
    explore=False,
    extra_cmds=None,
    require_semgrep=False,
    explore_seed=42,
    explore_steps=20,
    explore_out=None,
):
    """Run deterministic checks in order and return a structured result dict."""
    root = os.path.abspath(root)
    cfg = code_lint.load_config(root)
    app_dir = os.path.normpath(os.path.join(root, cfg.get("app_dir", ".") or "."))
    steps = []
    blocked = False
    failed = False

    def record(name, exit_code, detail="", warn_count=0):
        nonlocal blocked, failed
        if exit_code == 0:
            status = "ok"
        elif exit_code == 2 or exit_code in (124, 126, 127):
            status = "blocked"
            blocked = True
        else:
            status = "fail"
            failed = True
        steps.append({
            "name": name,
            "status": status,
            "exit": exit_code,
            "warnings": warn_count,
            "detail": detail,
        })

    # 1. Hybrid code lint (Python baseline + local Semgrep rules)
    cl = code_lint.lint_project(root, require_semgrep=require_semgrep)
    if cl["exit"] == 2:
        record("code_lint", 2, cl.get("reason", "semgrep blocked"))
    elif cl["exit"] == 1:
        summary = "; ".join(f"[{f['rule']}] {f['file']}:{f['line']}" for f in cl["fails"][:5])
        record("code_lint", 1, summary, warn_count=len(cl["warns"]))
    else:
        record("code_lint", 0, f"semgrep={cl['semgrep_status']}", warn_count=len(cl["warns"]))

    # 2. UI slop lint
    if not skip_ui_lint:
        ui_script = os.path.join(HERE, "ui_lint.py")
        rc, out = _run_cmd([sys.executable, ui_script, "--root", root], cwd=root, timeout=120, shell=False)
        record("ui_lint", 0 if rc == 0 else (2 if rc == 2 else 1), out)

    # 3. Project quality_commands from project/config.json
    qcmds = cfg.get("quality_commands") or []
    if isinstance(qcmds, list):
        for cmd in qcmds:
            if not isinstance(cmd, str) or not cmd.strip():
                continue
            rc, out = _run_cmd(cmd, cwd=app_dir, timeout=300, shell=True)
            record(f"quality: {cmd}", 0 if rc == 0 else (2 if rc in (124, 126, 127) else 1), out)

    # 4. Build command
    build_cmd = cfg.get("build", "")
    if not skip_build and isinstance(build_cmd, str) and build_cmd.strip():
        rc, out = _run_cmd(build_cmd, cwd=app_dir, timeout=900, shell=True)
        record(f"build: {build_cmd}", 0 if rc == 0 else (2 if rc in (124, 126, 127) else 1), out)

    # 5. Test command
    test_cmd = cfg.get("test", "")
    if not skip_test and isinstance(test_cmd, str) and test_cmd.strip():
        rc, out = _run_cmd(test_cmd, cwd=app_dir, timeout=900, shell=True)
        record(f"test: {test_cmd}", 0 if rc == 0 else (2 if rc in (124, 126, 127) else 1), out)

    # 6. Caller-supplied extra verification commands (e.g. fixed Playwright contract checks)
    for cmd in extra_cmds or []:
        if not cmd.strip():
            continue
        rc, out = _run_cmd(cmd, cwd=root, timeout=300, shell=True)
        record(f"extra: {cmd}", 0 if rc == 0 else (2 if rc in (124, 126, 127) else 1), out)

    # 7. Optional bounded Playwright state explorer
    if explore:
        target_url = (url or cfg.get("local_url") or "").strip()
        explore_script = os.path.join(HERE, "browser", "explore.mjs")
        if not target_url:
            record("explore", 2, "--explore requested but no --url or config.local_url provided")
        elif not os.path.isfile(explore_script):
            record("explore", 2, f"explore script missing: {explore_script}")
        else:
            out_dir = explore_out or os.path.join(root, "evidence", "explore")
            rc, out = _run_cmd(
                [
                    "node", explore_script, target_url,
                    "--out", out_dir,
                    "--seed", str(explore_seed),
                    "--steps", str(explore_steps),
                ],
                cwd=root,
                timeout=180,
                shell=False,
            )
            record("explore", 0 if rc == 0 else (2 if rc not in (0, 1) else 1), out)

    overall_exit = 2 if blocked else (1 if failed else 0)
    return {
        "status": "blocked" if blocked else ("fail" if failed else "ok"),
        "exit": overall_exit,
        "root": root,
        "steps": steps,
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description="Unified local precheck before LLM review or gate pass.")
    parser.add_argument("--root", default=os.getcwd(), help="Project root directory")
    parser.add_argument("--url", default="", help="Running local/live URL for --explore")
    parser.add_argument("--skip-ui-lint", action="store_true")
    parser.add_argument("--skip-build", action="store_true")
    parser.add_argument("--skip-test", action="store_true")
    parser.add_argument("--explore", action="store_true", help="Run Playwright state explorer against --url")
    parser.add_argument("--explore-seed", type=int, default=42)
    parser.add_argument("--explore-steps", type=int, default=20)
    parser.add_argument("--explore-out", default=None)
    parser.add_argument("--extra-cmd", action="append", default=[], help="Additional shell check command (repeatable)")
    parser.add_argument("--require-semgrep", action="store_true")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)

    result = run_precheck(
        root=args.root,
        url=args.url,
        skip_ui_lint=args.skip_ui_lint,
        skip_build=args.skip_build,
        skip_test=args.skip_test,
        explore=args.explore,
        extra_cmds=args.extra_cmd,
        require_semgrep=args.require_semgrep,
        explore_seed=args.explore_seed,
        explore_steps=args.explore_steps,
        explore_out=args.explore_out,
    )
    if args.json:
        print(json.dumps(result, indent=2))
        return result["exit"]

    for step in result["steps"]:
        tag = {"ok": "ok", "fail": "FAIL", "blocked": "BLOCKED"}[step["status"]]
        warn_txt = f" ({step['warnings']} warn)" if step["warnings"] else ""
        print(f"[{tag}] {step['name']}{warn_txt}")
        if step["status"] != "ok" and step["detail"]:
            print(f"       {step['detail']}")
    print(f"\nPRECHECK {result['status'].upper()}")
    return result["exit"]


if __name__ == "__main__":
    sys.exit(main())
