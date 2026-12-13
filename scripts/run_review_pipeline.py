#!/usr/bin/env python3
"""Run an ordered review plan with durable progress and bounded repair attempts."""
import argparse
import fcntl
import hashlib
import json
import subprocess
import sys
from pathlib import Path

from review_stage import save

REVIEW = Path(__file__).with_name("review_stage.py")


def invoke(argv, cwd, timeout, log):
    with log.open("w") as output:
        try:
            return subprocess.run(argv, cwd=cwd, stdout=output, stderr=subprocess.STDOUT,
                                  timeout=timeout, check=False).returncode
        except (OSError, subprocess.TimeoutExpired) as exc:
            print(exc, file=output)
            return 2


def run(plan_path, out, single, approved):
    plan_text = plan_path.read_bytes()
    stages = json.loads(plan_text)["stages"]
    names = [stage["id"] for stage in stages]
    if not stages or len(set(names)) != len(names) or any(
        not name or name in (".", "..") or "/" in name or "\\" in name for name in names
    ):
        raise ValueError("A plan needs unique stage IDs that are safe directory names.")
    if approved.difference(names):
        raise ValueError("Unknown approved stage ID.")
    for stage in stages:
        limit = stage.get("max_attempts", 1)
        if type(limit) is not int or limit < 1:
            raise ValueError("max_attempts must be a positive integer.")

    progress_path = out / "progress.json"
    fingerprint = hashlib.sha256(plan_text)
    for stage in stages:
        manifest = plan_path.parent / stage["review"]
        fingerprint.update(hashlib.sha256(manifest.read_bytes()).digest())
    signature = fingerprint.hexdigest()
    progress = {"plan_sha256": signature, "status": "running", "stages": {}}
    if progress_path.exists():
        progress = json.loads(progress_path.read_text())
        if progress["plan_sha256"] != signature:
            raise ValueError("The plan or a review manifest changed. Start a new run directory.")
        if progress.get("mode") == "single":
            single = True
    cwd = plan_path.parent

    def record(status, name=None):
        progress.update(status=status, current_stage=name, mode="single" if single else "multi")
        save(progress_path, progress)

    for stage in stages:
        name = stage["id"]
        entry = progress["stages"].setdefault(name, {"attempts": 0, "status": "pending"})
        status = entry["status"]
        if status in {"passed", "failed"}:
            if status == "passed":
                continue
            record("failed", name)
            return 1
        if stage.get("human_before") and not entry.get("approved"):
            if name not in approved:
                record("waiting_for_human", name)
                return 10
            entry["approved"] = True
        stage_out = out / name
        stage_out.mkdir(exist_ok=True)
        timeout = stage.get("timeout", 900)
        manifest = (cwd / stage["review"]).resolve()
        limit = stage.get("max_attempts", 1)

        while entry["attempts"] < limit:
            number = entry["attempts"] + 1
            command = stage.get("prepare") if number == 1 else stage.get("repair")
            entry["status"] = "running"
            record("running", name)
            if command and entry.get("prepared_attempt") != number:
                if invoke(command, cwd, timeout, stage_out / f"prepare-{number}.log"):
                    entry["status"] = "blocked"
                    record("blocked", name)
                    return 2
                entry["prepared_attempt"] = number
                record("running", name)

            # Retain previous incomplete or blocked evidence after a restart.
            review_out = stage_out / f"review-{number}"
            revision = 1
            while review_out.exists():
                revision += 1
                review_out = stage_out / f"review-{number}-{revision}"
            argv = [sys.executable, "-B", str(REVIEW), str(manifest), "--out", str(review_out)]
            if single:
                argv.append("--single")
            code = invoke(argv, cwd, timeout, stage_out / f"{review_out.name}.log")
            entry["last_review"] = str(review_out.relative_to(out))
            if (review_out / "result.json").is_file():
                report = json.loads((review_out / "result.json").read_text())
                single = single or report.get("mode") == "single"
            if code == 0:
                entry.update(status="passed", attempts=number)
                record("running", name)
                break
            if code != 1:
                entry["status"] = "blocked"
                record("blocked", name)
                return 2
            entry.update(status="rejected", attempts=number)
            record("running", name)
            if not stage.get("repair"):
                break
        if entry["status"] != "passed":
            entry["status"] = "failed"
            record("failed", name)
            return 1

    record("passed")
    return 0


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("plan", type=Path)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--single", action="store_true")
    parser.add_argument("--approve", action="append", default=[], metavar="STAGE_ID")
    args = parser.parse_args()
    try:
        out = args.out.resolve()
        out.mkdir(parents=True, exist_ok=True)
        with (out / "pipeline.lock").open("a") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            return run(args.plan.resolve(), out, args.single, set(args.approve))
    except (OSError, ValueError, TypeError, KeyError) as error:
        print(error, file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
