#!/usr/bin/env python3
"""Multi-VLM 3-candidate Mobbin reference evaluation and 1-skeleton lock.

    python3 scripts/select_mobbin_ref.py \
      --root . \
      --ref design/references/cand-1.png \
      --ref design/references/cand-2.png \
      --ref design/references/cand-3.png \
      [--brief project/brief.md] \
      [--judges vultr/mimo-v2.6-pro,vultr/qwen3.8-flash-next] \
      [--tiebreaker vultr/glm-5.3] \
      [--timeout 180] \
      [--out evidence/mobbin-selection/result.json]

Exit codes:
    0   locked primary skeleton (+ optional single borrowed detail) and wrote artifacts
    2   blocked (invalid arguments/images, invalid VLM schema, or provider error)

Standard library only.
"""
import argparse
import json
import subprocess
import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import review_stage  # noqa: E402
import visual_refine  # noqa: E402

DEFAULT_JUDGES = ["vultr/mimo-v2.6-pro", "vultr/qwen3.8-flash-next"]
DEFAULT_TIEBREAKER = "vultr/glm-5.3"


def _read_brief(path):
    if not path or not Path(path).is_file():
        return ""
    txt = Path(path).read_text(encoding="utf-8", errors="ignore").strip()
    return txt[:4000] + ("\n...[truncated]" if len(txt) > 4000 else "")


def _validate_vote(raw, candidate_keys):
    if not isinstance(raw, dict):
        raise review_stage.InvalidVerdict("Selection response must be a JSON object.")
    per_cand = raw.get("per_candidate")
    if not isinstance(per_cand, dict):
        raise review_stage.InvalidVerdict("per_candidate must be an object.")
    cleaned_cand = {}
    for key in candidate_keys:
        entry = per_cand.get(key)
        if not isinstance(entry, dict):
            raise review_stage.InvalidVerdict(f"per_candidate missing {key}.")
        strengths = entry.get("usable_strengths")
        weaknesses = entry.get("weaknesses_for_this_task")
        if (
            not isinstance(strengths, list)
            or not strengths
            or not all(isinstance(s, str) and s.strip() for s in strengths)
        ):
            raise review_stage.InvalidVerdict(f"per_candidate.{key}.usable_strengths must be a nonempty string list.")
        if (
            not isinstance(weaknesses, list)
            or not all(isinstance(w, str) and w.strip() for w in weaknesses)
        ):
            raise review_stage.InvalidVerdict(f"per_candidate.{key}.weaknesses_for_this_task must be a string list.")
        cleaned_cand[key] = {
            "usable_strengths": [s.strip() for s in strengths],
            "weaknesses_for_this_task": [w.strip() for w in weaknesses],
        }

    winner = raw.get("primary_winner")
    if not isinstance(winner, str) or winner not in candidate_keys:
        raise review_stage.InvalidVerdict(f"primary_winner must be one of {candidate_keys}.")
    reason = raw.get("reason")
    if not isinstance(reason, str) or not reason.strip():
        raise review_stage.InvalidVerdict("reason must be a nonempty string.")

    borrowed = raw.get("optional_borrowed_detail")
    cleaned_borrowed = None
    if borrowed is not None:
        if not isinstance(borrowed, dict):
            raise review_stage.InvalidVerdict("optional_borrowed_detail must be an object or null.")
        src = borrowed.get("from")
        detail = borrowed.get("detail")
        if not isinstance(src, str) or src not in candidate_keys or src == winner:
            raise review_stage.InvalidVerdict(
                "optional_borrowed_detail.from must name a candidate other than primary_winner."
            )
        if not isinstance(detail, str) or not detail.strip():
            raise review_stage.InvalidVerdict("optional_borrowed_detail.detail must be a nonempty string.")
        cleaned_borrowed = {"from": src, "detail": detail.strip()}

    return {
        "per_candidate": cleaned_cand,
        "primary_winner": winner,
        "reason": reason.strip(),
        "optional_borrowed_detail": cleaned_borrowed,
    }


def _load_config(root):
    cfg_path = Path(root) / "project" / "config.json"
    if not cfg_path.is_file():
        return {}
    try:
        return json.loads(cfg_path.read_text(encoding="utf-8") or "{}")
    except json.JSONDecodeError:
        return {}


def _ask_judge(model, prompt, candidate_keys, images, timeout, out_dir, call, fallback=None):
    active_model = model
    fallback_from = None
    attempt_prompt = prompt
    for attempt in range(2):
        try:
            raw = call(active_model, attempt_prompt, timeout, out_dir, images)
            return active_model, fallback_from, _validate_vote(raw, candidate_keys)
        except review_stage.ModelUnavailable:
            if fallback and fallback != active_model:
                fallback_from = active_model
                active_model = fallback
                try:
                    raw = call(active_model, attempt_prompt, timeout, out_dir, images)
                    return active_model, fallback_from, _validate_vote(raw, candidate_keys)
                except review_stage.InvalidVerdict as fexc:
                    if attempt == 0:
                        attempt_prompt = (
                            prompt
                            + f"\n\nPrevious response had invalid schema ({fexc}). "
                            "Return ONLY valid JSON matching the exact schema."
                        )
                        continue
                    raise
            raise
        except review_stage.InvalidVerdict as exc:
            if attempt == 0:
                attempt_prompt = (
                    prompt
                    + f"\n\nPrevious response had invalid schema ({exc}). "
                    "Return ONLY valid JSON matching the exact schema."
                )
                continue
            raise


def _render_selection_md(report):
    judges_summary = ", ".join(f"`{v['model']}` -> `{v['primary_winner']}`" for v in report["votes"])
    lines = [
        "# Mobbin Reference Selection Summary",
        "",
        f"- **Locked Primary Skeleton:** `{report['winner']}` (`{report['winner_source']}` -> `design/references/mobbin-primary.png`)",
        f"- **Selection Basis:** `{report['basis']}`",
        f"- **Judges:** {judges_summary}",
    ]
    if report.get("borrowed_detail"):
        bd = report["borrowed_detail"]
        lines.append(
            f"- **Single Borrowed Detail:** `{bd['from']}` (`{bd['source']}` -> `design/references/mobbin-secondary.png`): {bd['detail']}"
        )
    else:
        lines.append("- **Single Borrowed Detail:** None (compile strictly from the locked primary skeleton)")
    lines.extend([
        "",
        "> **Anti-Frankenstein Guardrail:** Build the entire desktop & mobile layout grid, spacing rhythm, and color system from `mobbin-primary.png` ONLY. Never merge layout skeletons or palettes across multiple candidates.",
        "",
        "## Per-Candidate VLM Extraction",
        "",
    ])
    for key, src_path in report["candidates"].items():
        tag = " **(LOCKED PRIMARY)**" if key == report["winner"] else ""
        lines.append(f"### `{key}`{tag} — `{src_path}`")
        for vote in report["votes"]:
            info = vote["per_candidate"][key]
            lines.append(f"- **Reviewer `{vote['model']}`** (picked `{vote['primary_winner']}`):")
            lines.append(f"  - Usable strengths: {'; '.join(info['usable_strengths'])}")
            if info["weaknesses_for_this_task"]:
                lines.append(f"  - Task mismatches/weaknesses: {'; '.join(info['weaknesses_for_this_task'])}")
        lines.append("")
    return "\n".join(lines)


def select_reference(
    root,
    refs,
    brief_path=None,
    judges=None,
    tiebreaker=None,
    fallback_model=None,
    timeout=180,
    out_path=None,
    call=None,
):
    root_path = Path(root).resolve()
    cfg = _load_config(root_path)
    if not refs or len(refs) < 2 or len(refs) > 4:
        return {"status": "blocked", "exit": 2, "reason": "Provide 2 to 4 --ref candidate images."}

    images = {}
    cand_paths = {}
    for idx, ref in enumerate(refs, 1):
        key = f"ref{idx}"
        try:
            images[key] = visual_refine._load_image_as_png(ref, key)
        except ValueError as exc:
            return {"status": "blocked", "exit": 2, "reason": str(exc)}
        cand_paths[key] = str(ref)

    candidate_keys = list(images.keys())
    raw_judges = judges or cfg.get("mobbin_judges") or DEFAULT_JUDGES
    judge_list = [j.strip() for j in raw_judges if j and str(j).strip()]
    if len(judge_list) < 2:
        return {"status": "blocked", "exit": 2, "reason": "Provide at least 2 primary VLM judges."}
    tb = (tiebreaker if tiebreaker is not None else (cfg.get("mobbin_tiebreaker") or DEFAULT_TIEBREAKER) or "").strip()
    fallback = (fallback_model or cfg.get("fallback_vision_model") or "").strip() or None

    brief_txt = _read_brief(brief_path or (root_path / "project" / "brief.md"))
    out_file = Path(out_path) if out_path else (root_path / "evidence" / "mobbin-selection" / "result.json")
    out_file.parent.mkdir(parents=True, exist_ok=True)

    schema_keys = ", ".join(f'"{k}"' for k in candidate_keys)
    prompt = (
        "You are a senior product designer selecting ONE primary UI/UX skeleton from real commercial Mobbin references.\n"
        f"Attached anonymized candidate images in order: {', '.join(candidate_keys)}.\n"
        "For EACH candidate, extract concrete usable strengths (layout, hierarchy, row density, state affordances) and task weaknesses.\n"
        "Then pick ONE `primary_winner` whose layout skeleton fits the product brief best.\n"
        "ANTI-FRANKENSTEIN RULE: Do NOT mix layout grids or color systems from multiple candidates. "
        "You may optionally name at most ONE concrete interaction/state detail to borrow from a runner-up (`optional_borrowed_detail`), or `null`.\n\n"
        "Return ONLY one valid JSON object with keys:\n"
        f'- "per_candidate": object keyed by {schema_keys}; each value has "usable_strengths" (nonempty string array) and "weaknesses_for_this_task" (string array)\n'
        f'- "primary_winner": one of {json.dumps(candidate_keys)}\n'
        '- "reason": why this ONE skeleton fits best\n'
        '- "optional_borrowed_detail": null OR {"from": "<other ref key>", "detail": "<one concrete interaction/state detail>"}\n\n'
        f"Product brief:\n{brief_txt or '(none provided)'}\n"
    )

    invoke = call or review_stage.call_opencode
    votes = []
    for model in judge_list:
        try:
            used_model, fb_from, verdict = _ask_judge(
                model, prompt, candidate_keys, images, timeout, out_file.parent, invoke, fallback=fallback
            )
        except (OSError, ValueError, review_stage.InvalidVerdict, review_stage.ModelUnavailable, subprocess.TimeoutExpired) as exc:
            return {"status": "blocked", "exit": 2, "reason": f"Judge {model} failed: {exc}"}
        entry = {"model": used_model, **verdict}
        if fb_from:
            entry["fallback_from"] = fb_from
        votes.append(entry)

    counts = Counter(v["primary_winner"] for v in votes)
    top_pick, top_count = counts.most_common(1)[0]
    if top_count == len(votes):
        winner = top_pick
        basis = "consensus"
    else:
        if tb and tb not in judge_list:
            try:
                used_tb, tb_fb_from, tb_verdict = _ask_judge(
                    tb, prompt, candidate_keys, images, timeout, out_file.parent, invoke, fallback=fallback
                )
            except (OSError, ValueError, review_stage.InvalidVerdict, review_stage.ModelUnavailable, subprocess.TimeoutExpired) as exc:
                return {"status": "blocked", "exit": 2, "reason": f"Tiebreaker {tb} failed: {exc}"}
            tb_entry = {"model": used_tb, **tb_verdict}
            if tb_fb_from:
                tb_entry["fallback_from"] = tb_fb_from
            votes.append(tb_entry)
            counts = Counter(v["primary_winner"] for v in votes)
            top_pick, top_count = counts.most_common(1)[0]
            if top_count >= 2:
                winner = top_pick
                basis = "tiebreaker"
            else:
                winner = votes[0]["primary_winner"]
                basis = "primary_fallback"
        elif top_count > len(votes) / 2:
            winner = top_pick
            basis = "majority"
        else:
            winner = votes[0]["primary_winner"]
            basis = "primary_fallback"

    borrowed_detail = None
    for v in votes:
        bd = v.get("optional_borrowed_detail")
        if v["primary_winner"] == winner and bd and bd["from"] != winner:
            borrowed_detail = {
                "from": bd["from"],
                "source": cand_paths[bd["from"]],
                "detail": bd["detail"],
            }
            break

    ref_dir = root_path / "design" / "references"
    ref_dir.mkdir(parents=True, exist_ok=True)
    primary_out = ref_dir / "mobbin-primary.png"
    primary_out.write_bytes(images[winner])
    secondary_out = None
    if borrowed_detail:
        secondary_out = ref_dir / "mobbin-secondary.png"
        secondary_out.write_bytes(images[borrowed_detail["from"]])

    report = {
        "status": "ok",
        "exit": 0,
        "winner": winner,
        "winner_source": cand_paths[winner],
        "basis": basis,
        "borrowed_detail": borrowed_detail,
        "candidates": cand_paths,
        "votes": votes,
        "primary_png": str(primary_out),
        "secondary_png": str(secondary_out) if secondary_out else None,
    }
    md_path = ref_dir / "mobbin-selection.md"
    md_path.write_text(_render_selection_md(report), encoding="utf-8")
    report["selection_md"] = str(md_path)
    out_file.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return report


def main(argv=None):
    parser = argparse.ArgumentParser(description="Multi-VLM 3-candidate Mobbin reference selector.")
    parser.add_argument("--root", default=".", help="Project root directory")
    parser.add_argument("--ref", action="append", required=True, help="Candidate Mobbin screenshot (pass 2-4 times)")
    parser.add_argument("--brief", default=None, help="Optional project/brief.md path")
    parser.add_argument("--judges", default=None, help="Comma-separated primary VLM model IDs")
    parser.add_argument("--tiebreaker", default=None, help="Tiebreaker VLM model ID on primary disagreement")
    parser.add_argument("--fallback", default=None, help="Fallback vision model ID if primary quota is exhausted")
    parser.add_argument("--timeout", type=int, default=180)
    parser.add_argument("--out", default=None, help="Output JSON report path")

    args = parser.parse_args(argv)
    judges = [j.strip() for j in args.judges.split(",") if j.strip()] if args.judges else None
    res = select_reference(
        root=args.root,
        refs=args.ref,
        brief_path=args.brief,
        judges=judges,
        tiebreaker=args.tiebreaker,
        fallback_model=args.fallback,
        timeout=args.timeout,
        out_path=args.out,
    )
    print(json.dumps({k: v for k, v in res.items() if k != "votes"} | {"vote_count": len(res.get("votes", []))}, indent=2, ensure_ascii=False))
    return res["exit"]


if __name__ == "__main__":
    sys.exit(main())
