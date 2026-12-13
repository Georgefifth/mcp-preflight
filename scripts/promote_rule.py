#!/usr/bin/env python3
"""Verify and promote candidate Semgrep rules from evidence/rule-proposals/ into rules/code/.

    python3 scripts/promote_rule.py verify <proposal-dir> [--pipeline path]
    python3 scripts/promote_rule.py promote <proposal-dir> --pipeline path [--severity warning|error]

Exit codes:
    0   verified / promoted cleanly
    1   proposal invalid, false positive/negative, ID collision, or regression failed
    2   blocked (invalid args or semgrep missing)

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
DEFAULT_PIPELINE = os.path.normpath(os.path.join(HERE, ".."))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import code_lint  # noqa: E402

RULE_ID_LINE_RE = re.compile(r"^\s*-\s+id:\s*['\"]?([A-Za-z0-9._-]+)['\"]?\s*(?:#.*)?$", re.M)
SAFE_ID_RE = re.compile(r"^[a-z0-9][a-z0-9_-]{1,80}$")
SEVERITY_LINE_RE = re.compile(r"^(\s*severity:\s*)(?:ERROR|WARNING|INFO)\b", re.M)


def read_text(path):
    with open(path, encoding="utf-8", errors="ignore") as f:
        return f.read()


def collect_existing_rule_ids(rules_dir):
    ids = set()
    if not os.path.isdir(rules_dir):
        return ids
    for fname in sorted(os.listdir(rules_dir)):
        if not fname.endswith((".yaml", ".yml")):
            continue
        txt = read_text(os.path.join(rules_dir, fname))
        ids.update(RULE_ID_LINE_RE.findall(txt))
    return ids


def parse_single_rule(rule_text):
    ids = RULE_ID_LINE_RE.findall(rule_text)
    if len(ids) != 1:
        raise ValueError(f"rule.yaml must define exactly 1 rule id under rules:, found {len(ids)}")
    rule_id = ids[0]
    if not SAFE_ID_RE.match(rule_id):
        raise ValueError(f"Invalid rule id {rule_id!r}; use lowercase letters, digits, '-' or '_'.")
    for req_key in ("rules:", "message:", "languages:", "severity:"):
        if not re.search(rf"^\s*{re.escape(req_key)}", rule_text, re.M):
            raise ValueError(f"rule.yaml is missing required key '{req_key[:-1]}'.")
    return rule_id


def verify_proposal(proposal_dir, pipeline_root=DEFAULT_PIPELINE):
    proposal_dir = os.path.abspath(proposal_dir)
    pipeline_root = os.path.abspath(pipeline_root)
    errors = []

    if not os.path.isdir(proposal_dir):
        return {"exit": 1, "errors": [f"Proposal directory not found: {proposal_dir}"]}

    rule_path = os.path.join(proposal_dir, "rule.yaml")
    readme_path = os.path.join(proposal_dir, "README.md")
    if not os.path.isfile(rule_path):
        errors.append("Missing rule.yaml")
    if not os.path.isfile(readme_path) or len(read_text(readme_path).strip()) < 10:
        errors.append("Missing or empty README.md explaining bug provenance")

    entries = sorted(f for f in os.listdir(proposal_dir) if os.path.isfile(os.path.join(proposal_dir, f)))
    bads = [f for f in entries if f.startswith("bad.") and len(f) > 4]
    goods = [f for f in entries if f.startswith("good.") and len(f) > 5]
    if len(bads) != 1:
        errors.append(f"Proposal must have exactly 1 bad.<ext> fixture, found {bads}")
    if len(goods) != 1:
        errors.append(f"Proposal must have exactly 1 good.<ext> fixture, found {goods}")

    if errors:
        return {"exit": 1, "errors": errors}

    rule_text = read_text(rule_path)
    try:
        rule_id = parse_single_rule(rule_text)
    except ValueError as exc:
        return {"exit": 1, "errors": [str(exc)]}

    rules_code_dir = os.path.join(pipeline_root, "rules", "code")
    if rule_id in collect_existing_rule_ids(rules_code_dir):
        return {"exit": 1, "errors": [f"Rule id {rule_id!r} already exists in {rules_code_dir}"]}
    if os.path.exists(os.path.join(rules_code_dir, f"{rule_id}.yaml")):
        return {"exit": 1, "errors": [f"Target file {rule_id}.yaml already exists in {rules_code_dir}"]}

    semgrep_bin = code_lint.resolve_semgrep_bin()
    if not semgrep_bin:
        return {"exit": 2, "errors": ["semgrep is required to verify rule proposals."]}

    val = subprocess.run(
        [semgrep_bin, "--validate", "--config", rule_path, "--metrics=off", "--disable-version-check"],
        capture_output=True, text=True, timeout=60, check=False,
    )
    if val.returncode != 0:
        return {"exit": 1, "errors": [f"semgrep --validate failed: {(val.stderr or val.stdout).strip()[-500:]}"]}

    bad_path = os.path.join(proposal_dir, bads[0])
    good_path = os.path.join(proposal_dir, goods[0])
    scan = subprocess.run(
        [
            semgrep_bin, "scan", "--config", rule_path,
            "--metrics=off", "--disable-version-check", "--json", "--quiet",
            bad_path, good_path,
        ],
        capture_output=True, text=True, timeout=60, check=False,
    )
    if scan.returncode not in (0, 1):
        return {"exit": 2, "errors": [f"semgrep scan failed ({scan.returncode}): {scan.stderr.strip()[-400:]}"]}

    try:
        results = json.loads(scan.stdout or "{}").get("results", [])
    except json.JSONDecodeError as exc:
        return {"exit": 2, "errors": [f"semgrep returned invalid JSON: {exc}"]}

    bad_hits = [
        r for r in results
        if os.path.abspath(r.get("path", "")) == os.path.abspath(bad_path)
        and str(r.get("check_id", "")).split(".")[-1] == rule_id
    ]
    good_hits = [
        r for r in results
        if os.path.abspath(r.get("path", "")) == os.path.abspath(good_path)
    ]

    if not bad_hits:
        errors.append(f"Rule {rule_id!r} produced 0 matches on {bads[0]} (must catch bad code).")
    if good_hits:
        errors.append(f"Rule {rule_id!r} produced {len(good_hits)} false positive(s) on {goods[0]} (must be 0).")

    if errors:
        return {"exit": 1, "rule_id": rule_id, "errors": errors}
    return {
        "exit": 0,
        "rule_id": rule_id,
        "bad_file": bads[0],
        "good_file": goods[0],
        "bad_matches": len(bad_hits),
    }


def promote_proposal(proposal_dir, pipeline_root, severity=None):
    proposal_dir = os.path.abspath(proposal_dir)
    pipeline_root = os.path.abspath(pipeline_root)
    check = verify_proposal(proposal_dir, pipeline_root=pipeline_root)
    if check["exit"] != 0:
        return check

    rule_id = check["rule_id"]
    target_yaml = os.path.join(pipeline_root, "rules", "code", f"{rule_id}.yaml")
    target_test_dir = os.path.join(pipeline_root, "rules", "tests", rule_id)
    os.makedirs(os.path.dirname(target_yaml), exist_ok=True)
    os.makedirs(target_test_dir, exist_ok=True)

    rule_text = read_text(os.path.join(proposal_dir, "rule.yaml"))
    if severity:
        sev_upper = severity.upper()
        rule_text = SEVERITY_LINE_RE.sub(rf"\g<1>{sev_upper}", rule_text, count=1)

    created_yaml = False
    try:
        with open(target_yaml, "w", encoding="utf-8") as f:
            f.write(rule_text)
        created_yaml = True
        for fname in (check["bad_file"], check["good_file"], "README.md"):
            shutil.copy2(os.path.join(proposal_dir, fname), os.path.join(target_test_dir, fname))

        env = os.environ.copy()
        env["PYTHONDONTWRITEBYTECODE"] = "1"
        reg = subprocess.run(
            [sys.executable, "-m", "unittest", "discover", "-s", "scripts", "-p", "test_code_lint.py"],
            cwd=pipeline_root,
            env=env,
            capture_output=True,
            text=True,
            timeout=180,
            check=False,
        )
        if reg.returncode != 0:
            raise RuntimeError(f"Regression suite failed after promotion:\n{(reg.stdout + reg.stderr)[-1000:]}")
    except Exception as exc:
        if created_yaml and os.path.exists(target_yaml):
            os.remove(target_yaml)
        if os.path.isdir(target_test_dir):
            shutil.rmtree(target_test_dir, ignore_errors=True)
        return {"exit": 1, "rule_id": rule_id, "errors": [str(exc)]}

    return {
        "exit": 0,
        "rule_id": rule_id,
        "promoted_rule": target_yaml,
        "promoted_tests": target_test_dir,
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description="Verify and promote candidate Semgrep rule proposals.")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_ver = sub.add_parser("verify", help="Verify proposal rule + bad/good fixtures")
    p_ver.add_argument("proposal", help="Path to proposal directory")
    p_ver.add_argument("--pipeline", default=DEFAULT_PIPELINE, help="Pipeline root directory")

    p_pro = sub.add_parser("promote", help="Promote verified proposal into pipeline rules/code/")
    p_pro.add_argument("proposal", help="Path to proposal directory")
    p_pro.add_argument("--pipeline", required=True, help="Pipeline root directory")
    p_pro.add_argument("--severity", choices=["warning", "error"], default=None)

    args = parser.parse_args(argv)
    if args.cmd == "verify":
        res = verify_proposal(args.proposal, pipeline_root=args.pipeline)
    else:
        res = promote_proposal(args.proposal, pipeline_root=args.pipeline, severity=args.severity)

    print(json.dumps(res, indent=2))
    return res["exit"]


if __name__ == "__main__":
    sys.exit(main())
