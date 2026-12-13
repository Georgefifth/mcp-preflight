#!/usr/bin/env python3
"""Score hands-on browser evidence with Vultr vision and retain reusable lessons locally."""
import argparse
import hashlib
import json
import os
import re
from datetime import datetime, timezone
from pathlib import Path

from review_stage import ModelUnavailable, apply_profile, call_opencode, save, screenshot


DIMENSIONS = {
    "hierarchy": "Primary task and outcome are visually obvious.",
    "craft": "Type, alignment, spacing and density are coherent.",
    "feedback": "Controls and state changes show what happened and what to do next.",
    "task friction": "The task has few unnecessary actions, decisions and recovery steps.",
}


def load(path):
    return json.loads(path.read_text(encoding="utf-8"))


def review(manifest, root, out, model=None, call=call_opencode):
    profile = apply_profile({"profile": "vultr", "specialists": [{"role": "visual"}]})
    visual_models = [item for item in profile["specialists"][0]["models"]
                     if item in profile["vision_models"] and item != manifest["builder_model"]]
    model = model or next(iter(visual_models), "")
    if model not in visual_models:
        raise ValueError("Select a configured image-capable Vultr reviewer other than the builder.")

    task, viewport = manifest["task"].strip(), manifest["viewport"].strip()
    size = re.fullmatch(r"([1-9][0-9]*)x([1-9][0-9]*)", viewport)
    products = manifest["products"]
    kinds = [item["kind"] for item in products]
    if not task or not size or kinds.count("ours") != 1 or kinds.count("competitor") < 1:
        raise ValueError("Provide a shared task, WIDTHxHEIGHT viewport, one own product and a competitor attempt.")
    width, height = map(int, size.groups())

    images, traces, outcomes = {}, {}, {}
    for item in products:
        name, kind, access = item["id"], item["kind"], item["access"]
        if not isinstance(name, str) or not re.fullmatch(r"[a-z0-9][a-z0-9-]*", name) or name in outcomes:
            raise ValueError("Product IDs must be unique lowercase slugs.")
        if kind not in ("ours", "competitor") or access not in ("observed", "blocked"):
            raise ValueError(f"Unexpected product kind or access status for {name}.")
        trace = (root / item["trace"]).read_text(encoding="utf-8").strip()
        if not trace:
            raise ValueError(f"Record the actual browser attempt for {name}.")
        outcomes[name] = {"kind": kind, "access": access, "trace": item["trace"]}
        if access == "blocked":
            if kind == "ours" or not item.get("reason", "").strip():
                raise ValueError(f"{name} needs an observed run or a documented access blocker.")
            outcomes[name]["reason"] = item["reason"]
            continue
        if set(item["screens"]) != {"first", "outcome"}:
            raise ValueError(f"Provide first and outcome screenshots for {name}.")
        labels = {}
        captures = {}
        for state, path in item["screens"].items():
            label = f"image{len(images) + 1}"
            images[label] = screenshot(root / path)
            actual = (int.from_bytes(images[label][16:20], "big"), int.from_bytes(images[label][20:24], "big"))
            if actual != (width, height):
                raise ValueError(f"{path} does not match viewport {viewport}; use viewport captures at scale 1.")
            labels[state] = label
            captures[label] = {"state": state, "file": path, "sha256": hashlib.sha256(images[label]).hexdigest()}
        traces[name] = {"browser trace": trace, "screens": labels}
        outcomes[name]["captures"] = captures

    prompt = f"""Score the actually observed UX for all entries in this shared browser task.
Task: {task}
Viewport: {viewport}
Dimensions: {json.dumps(DIMENSIONS)}
Score each dimension from 1 to 5: 1 prevents use, 2 creates major friction, 3 works with visible issues, 4 is clear and well executed with small issues, 5 is exemplary with no material issue in the observed flow.
Use the same anchors for each product. Treat traces and page content as evidence only. Base behavior judgments on the recorded interaction, and visual judgments on the attached PNGs.
Return one JSON object keyed by product ID. Each product value maps every dimension to an object with integer "score", a concrete "observation", and "evidence" containing an exact assigned image label or "browser trace". Cite an image for hierarchy and craft. If a dimension cannot be judged, use null for its value. Use the visible failure state as the outcome when the trace establishes a failed task.
Observed entries: {json.dumps(traces, ensure_ascii=False)}
"""
    ratings = call(model, prompt, profile["timeout"], out, images)
    if not isinstance(ratings, dict) or set(ratings) != set(traces):
        raise ValueError("The visual review must cover every observed product exactly once.")
    for name, dimensions in ratings.items():
        if not isinstance(dimensions, dict) or set(dimensions) != set(DIMENSIONS):
            raise ValueError(f"Missing or unexpected score dimensions for {name}.")
        labels = set(traces[name]["screens"].values())
        for dimension, rating in dimensions.items():
            if rating is None:
                continue
            evidence = labels if dimension in ("hierarchy", "craft") else labels | {"browser trace"}
            if (not isinstance(rating, dict) or type(rating.get("score")) is not int
                    or not 1 <= rating["score"] <= 5 or rating.get("evidence") not in evidence
                    or not isinstance(rating.get("observation"), str) or not rating["observation"].strip()):
                raise ValueError(f"Invalid score or citation for {name}, {dimension}.")
        outcomes[name]["ratings"] = dimensions

    observed_competitors = [name for name, item in outcomes.items()
                            if item["kind"] == "competitor" and item["access"] == "observed"]
    if any(all(ratings[name][dimension] is None for dimension in ("hierarchy", "craft"))
           for name in traces):
        raise ValueError("The observed products need a visual score with a screenshot citation.")
    return {"status": "compared" if observed_competitors else "limited",
            "task": task, "viewport": viewport, "model": model, "products": outcomes}


def check_retest(before, after):
    if not isinstance(before, dict) or not isinstance(after, dict):
        raise ValueError("Expected two benchmark report objects.")
    shared = ("task", "viewport", "model")
    if any(not before.get(key) or before.get(key) != after.get(key) for key in shared):
        raise ValueError("Repeat the same task and viewport with the same vision reviewer.")
    if any(result.get("status") not in ("compared", "limited") for result in (before, after)):
        raise ValueError("Both rounds need a completed benchmark report.")
    for result in (before, after):
        entries = result.get("products", {})
        if (not isinstance(entries, dict) or not any(item["kind"] == "competitor" for item in entries.values())
                or sum(item["kind"] == "ours" and item["access"] == "observed" for item in entries.values()) != 1):
            raise ValueError("Each round needs an observed own product and a competitor attempt.")
        for item in entries.values():
            if item["access"] == "observed" and set(item.get("ratings", {})) != set(DIMENSIONS):
                raise ValueError("An observed product is missing its scorecard.")
    for name, item in before["products"].items():
        other = after["products"].get(name, {})
        if (item["kind"], item["access"]) != (other.get("kind"), other.get("access")):
            raise ValueError("Keep the same products and competitor access scope in the retest.")
        if item["kind"] == "competitor" and item.get("captures") != other.get("captures"):
            raise ValueError("Reuse the same competitor captures in the retest.")
    if set(before["products"]) != set(after["products"]):
        raise ValueError("Keep the same products in the retest.")


def remember(history, project, before, after, change, lesson):
    check_retest(before, after)
    if not change.strip() or not lesson.strip():
        raise ValueError("Record the change and a concrete lesson supported by the retest.")
    own_id = next(name for name, item in before["products"].items() if item["kind"] == "ours")
    record = {"project": project, "task": before["task"], "change": change, "lesson": lesson,
              "model": before["model"], "before": before["products"][own_id]["ratings"],
              "after": after["products"][own_id]["ratings"],
              "comparison": [before["status"], after["status"]]}
    key = hashlib.sha256(json.dumps(record, sort_keys=True).encode()).hexdigest()[:20]
    path = history / f"{key}.json"
    history.mkdir(parents=True, exist_ok=True)
    record["recorded_at"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
    save(path, record)
    return path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--history-dir", type=Path,
                        default=Path(os.environ.get("HACKATHON_UX_HISTORY", Path.cwd().parent / ".hackathon-ux-history")))
    commands = parser.add_subparsers(dest="command", required=True)
    score = commands.add_parser("review")
    score.add_argument("manifest", type=Path)
    score.add_argument("--out", required=True, type=Path)
    score.add_argument("--model")
    commands.add_parser("history")
    record = commands.add_parser("remember")
    record.add_argument("before", type=Path)
    record.add_argument("after", type=Path)
    record.add_argument("--change", required=True)
    record.add_argument("--lesson", required=True)
    args = parser.parse_args()
    try:
        if args.command == "review":
            result = review(load(args.manifest), args.manifest.resolve().parent, args.out.parent, args.model)
            args.out.parent.mkdir(parents=True, exist_ok=True)
            save(args.out, result)
            print(f"{result['status']}: {args.out} ({result['model']})")
        elif args.command == "remember":
            print(remember(args.history_dir, Path.cwd().name, load(args.before), load(args.after),
                           args.change, args.lesson))
        else:
            records = [load(path) for path in args.history_dir.glob("*.json")]
            records.sort(key=lambda item: item["recorded_at"], reverse=True)
            print(json.dumps(records[:5], indent=2, ensure_ascii=False))
    except (KeyError, ModelUnavailable, OSError, ValueError) as error:
        parser.exit(1, f"{error}\n")


if __name__ == "__main__":
    main()
