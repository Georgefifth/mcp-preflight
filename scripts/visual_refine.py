#!/usr/bin/env python3
"""Closed-loop VLM visual diff critique against approved direction, tokens, and Mobbin references.

    python3 scripts/visual_refine.py critique \
      --root . \
      --desktop evidence/probe/desktop-fold.png \
      --mobile evidence/probe/mobile-fold.png \
      [--ref design/references/mobbin-primary.png ...] \
      [--direction design/direction.md] \
      [--tokens design/tokens.css] \
      [--model vultr/mimo-v2.6-pro] \
      [--builder-model <model-id>] \
      [--timeout 180] \
      [--out evidence/visual-refine/round-01.json]

Exit codes:
    0   grade == "commercial", pass == true, and zero high-severity defects
    1   visual refinement needed (companion .md CSS patch brief written if --out set)
    2   blocked (missing/invalid PNG, self-review, invalid schema, or model/provider error)

Standard library only.
"""
import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import review_stage  # noqa: E402

PNG_SIG = b"\x89PNG\r\n\x1a\n"
JPEG_SIG = b"\xff\xd8\xff"
DEFAULT_MODEL = "vultr/mimo-v2.6-pro"
VALID_GRADES = {"weak", "passable", "commercial"}
VALID_SEVERITIES = {"high", "medium"}
VALID_VIEWPORTS = {"desktop", "mobile", "both"}


def _read_text_limited(path, limit=4000):
    if not path or not Path(path).is_file():
        return ""
    txt = Path(path).read_text(encoding="utf-8", errors="ignore").strip()
    if len(txt) <= limit:
        return txt
    return txt[:limit] + "\n...[truncated]"


def _load_image_as_png(path_str, label):
    p = Path(path_str)
    if not p.is_file():
        raise ValueError(f"Missing {label} screenshot: {p}")
    data = p.read_bytes()
    if data.startswith(PNG_SIG):
        return data
    is_webp = len(data) >= 12 and data[:4] == b"RIFF" and data[8:12] == b"WEBP"
    is_jpeg = data.startswith(JPEG_SIG)
    if is_webp or is_jpeg:
        ffmpeg = shutil.which("ffmpeg")
        if not ffmpeg:
            raise ValueError(f"{label} is WebP/JPEG and ffmpeg is unavailable to convert to PNG: {p}")
        with tempfile.TemporaryDirectory(prefix="vr-img-") as tmp:
            out_png = Path(tmp) / "converted.png"
            proc = subprocess.run(
                [ffmpeg, "-loglevel", "error", "-y", "-i", str(p), "-frames:v", "1", str(out_png)],
                capture_output=True, text=True, timeout=30, check=False,
            )
            if proc.returncode != 0 or not out_png.is_file():
                raise ValueError(f"Failed to convert {label} to PNG ({p}): {proc.stderr.strip()}")
            converted = out_png.read_bytes()
            if not converted.startswith(PNG_SIG):
                raise ValueError(f"Converted {label} did not produce a valid PNG: {p}")
            return converted
    raise ValueError(f"Invalid image format for {label} (expected PNG, WebP, or JPEG): {p}")


def _load_config(root):
    cfg_path = Path(root) / "project" / "config.json"
    if not cfg_path.is_file():
        return {}
    try:
        return json.loads(cfg_path.read_text(encoding="utf-8") or "{}")
    except json.JSONDecodeError:
        return {}


def validate_critique(raw):
    if not isinstance(raw, dict):
        raise review_stage.InvalidVerdict("Critique response must be a JSON object.")
    grade = raw.get("grade")
    if not isinstance(grade, str) or grade not in VALID_GRADES:
        raise review_stage.InvalidVerdict(f"grade must be one of {sorted(VALID_GRADES)}.")
    passed = raw.get("pass")
    if not isinstance(passed, bool):
        raise review_stage.InvalidVerdict("pass must be a boolean.")
    summary = raw.get("summary")
    if not isinstance(summary, str) or not summary.strip():
        raise review_stage.InvalidVerdict("summary must be a nonempty string.")
    defects_raw = raw.get("defects")
    if not isinstance(defects_raw, list):
        raise review_stage.InvalidVerdict("defects must be a JSON array.")
    defects = []
    for i, item in enumerate(defects_raw):
        if not isinstance(item, dict):
            raise review_stage.InvalidVerdict(f"defects[{i}] must be an object.")
        sev = item.get("severity")
        vp = item.get("viewport")
        area = item.get("area")
        obs = item.get("observed")
        fix = item.get("fix_css")
        if sev not in VALID_SEVERITIES:
            raise review_stage.InvalidVerdict(f"defects[{i}].severity must be 'high' or 'medium'.")
        if vp not in VALID_VIEWPORTS:
            raise review_stage.InvalidVerdict(f"defects[{i}].viewport must be desktop, mobile, or both.")
        for fname, val in (("area", area), ("observed", obs), ("fix_css", fix)):
            if not isinstance(val, str) or not val.strip():
                raise review_stage.InvalidVerdict(f"defects[{i}].{fname} must be a nonempty string.")
        defects.append({
            "severity": sev,
            "viewport": vp,
            "area": area.strip(),
            "observed": obs.strip(),
            "fix_css": fix.strip(),
        })
    return {
        "grade": grade,
        "pass": passed,
        "summary": summary.strip(),
        "defects": defects,
    }


def render_patch_brief(report):
    lines = [
        "# Visual Refinement Brief",
        "",
        f"- **Model:** `{report['model']}`",
        f"- **Model grade:** `{report['grade']}` (model pass=`{report['model_pass']}`, effective pass=`{report['effective_pass']}`)",
        f"- **Summary:** {report['summary']}",
        "",
    ]
    defects = report.get("defects") or []
    if not defects:
        lines.append("No defects reported.")
    else:
        ordered = sorted(defects, key=lambda d: 0 if d["severity"] == "high" else 1)[:6]
        lines.append("## Defects & CSS/Layout Fixes (Top 6)")
        lines.append("")
        for idx, d in enumerate(ordered, 1):
            lines.append(f"{idx}. **[{d['severity'].upper()} | {d['viewport']}] {d['area']}**")
            lines.append(f"   - Observed: {d['observed']}")
            lines.append(f"   - Fix: {d['fix_css']}")
    return "\n".join(lines) + "\n"


def critique(
    root,
    desktop,
    mobile,
    refs=None,
    direction=None,
    tokens=None,
    model=None,
    fallback_model=None,
    builder_model=None,
    timeout=180,
    out_path=None,
    call=None,
):
    root_path = Path(root).resolve()
    cfg = _load_config(root_path)
    chosen_model = (model or cfg.get("visual_refine_model") or DEFAULT_MODEL).strip()
    fallback = (fallback_model or cfg.get("fallback_vision_model") or "").strip() or None
    if builder_model and builder_model.strip() == chosen_model:
        return {
            "status": "blocked",
            "exit": 2,
            "reason": f"Self-review blocked: visual critique model {chosen_model!r} matches builder_model.",
        }

    try:
        images = {
            "desktop": _load_image_as_png(desktop, "desktop"),
            "mobile": _load_image_as_png(mobile, "mobile"),
        }
        for idx, ref_path in enumerate(refs or [], 1):
            images[f"reference{idx}"] = _load_image_as_png(ref_path, f"reference{idx}")
    except ValueError as exc:
        return {"status": "blocked", "exit": 2, "reason": str(exc)}

    dir_path = Path(direction) if direction else (root_path / "design" / "direction.md")
    tok_path = Path(tokens) if tokens else (root_path / "design" / "tokens.css")
    dir_txt = _read_text_limited(dir_path)
    tok_txt = _read_text_limited(tok_path)

    image_legend = ["desktop (live 1440/1366 screenshot)", "mobile (live 390px screenshot)"]
    for idx in range(1, len(refs or []) + 1):
        image_legend.append(f"reference{idx} (target design reference)")

    prompt = (
        "You are a strict senior product designer reviewing live desktop and mobile screenshots of a web app.\n"
        f"Attached images in order: {', '.join(image_legend)}.\n"
        "Compare the live build against the approved direction, tokens, and any attached design references.\n"
        "Check for: type hierarchy errors, excessive empty margins or stretched mobile cards on desktop, "
        "redundant status pills/buttons, unclear selected/active states, clipped rows under sticky bars, "
        "excessive box borders where hairlines/spacing would read cleaner, and mobile crampedness.\n\n"
        "Return ONLY one valid JSON object with keys:\n"
        '- "grade": "weak" | "passable" | "commercial"\n'
        '- "pass": boolean (true ONLY if it genuinely looks like a finished commercial product ready to ship)\n'
        '- "summary": concise 1-sentence honest verdict\n'
        '- "defects": array of objects (empty [] only if none), each with:\n'
        '  - "severity": "high" | "medium"\n'
        '  - "viewport": "desktop" | "mobile" | "both"\n'
        '  - "area": short UI area name\n'
        '  - "observed": concrete visual flaw observed in the live screenshot\n'
        '  - "fix_css": specific, actionable CSS/layout fix (using design/tokens.css variables when available)\n\n'
        f"Approved direction ({dir_path.name}):\n{dir_txt or '(none provided)'}\n\n"
        f"Compiled tokens ({tok_path.name}):\n{tok_txt or '(none provided)'}\n"
    )

    invoke = call or review_stage.call_opencode
    parsed = None
    last_error = None
    fallback_reason = None
    active_model = chosen_model
    attempt_prompt = prompt
    for attempt in range(2):
        try:
            raw = invoke(active_model, attempt_prompt, timeout, Path(out_path).parent if out_path else None, images)
            parsed = validate_critique(raw)
            break
        except review_stage.ModelUnavailable as exc:
            if fallback and fallback != active_model and (not builder_model or fallback != builder_model.strip()):
                fallback_reason = f"Quota exhausted for {active_model}; fell back to {fallback}"
                active_model = fallback
                try:
                    raw = invoke(active_model, attempt_prompt, timeout, Path(out_path).parent if out_path else None, images)
                    parsed = validate_critique(raw)
                    break
                except review_stage.InvalidVerdict as fexc:
                    last_error = str(fexc)
                    if attempt == 0:
                        attempt_prompt = prompt + f"\n\nPrevious response had an invalid schema ({fexc}). Return ONLY valid JSON matching the exact schema."
                        continue
                    return {"status": "blocked", "exit": 2, "reason": f"Invalid VLM critique schema: {last_error}"}
                except (OSError, ValueError, review_stage.ModelUnavailable, subprocess.TimeoutExpired) as fexc:
                    return {"status": "blocked", "exit": 2, "reason": f"Visual critique fallback failed: {fexc}"}
            return {"status": "blocked", "exit": 2, "reason": f"Visual critique call failed: {exc}"}
        except review_stage.InvalidVerdict as exc:
            last_error = str(exc)
            if attempt == 0:
                attempt_prompt = prompt + f"\n\nPrevious response had an invalid schema ({exc}). Return ONLY valid JSON matching the exact schema."
                continue
            return {"status": "blocked", "exit": 2, "reason": f"Invalid VLM critique schema: {last_error}"}
        except (OSError, ValueError, subprocess.TimeoutExpired) as exc:
            return {"status": "blocked", "exit": 2, "reason": f"Visual critique call failed: {exc}"}

    has_high = any(d["severity"] == "high" for d in parsed["defects"])
    effective_pass = (parsed["grade"] == "commercial") and bool(parsed["pass"]) and not has_high

    report = {
        "status": "passed" if effective_pass else "refine",
        "exit": 0 if effective_pass else 1,
        "model": active_model,
        "grade": parsed["grade"],
        "model_pass": parsed["pass"],
        "effective_pass": effective_pass,
        "summary": parsed["summary"],
        "defects": parsed["defects"],
        "desktop": str(desktop),
        "mobile": str(mobile),
        "references": [str(r) for r in (refs or [])],
    }
    if fallback_reason:
        report["fallback_reason"] = fallback_reason

    if out_path:
        out_file = Path(out_path)
        out_file.parent.mkdir(parents=True, exist_ok=True)
        out_file.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        brief_file = out_file.with_suffix(".md")
        brief_file.write_text(render_patch_brief(report), encoding="utf-8")
        report["brief_path"] = str(brief_file)

    return report


def main(argv=None):
    parser = argparse.ArgumentParser(description="Closed-loop VLM visual diff critique.")
    sub = parser.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("critique", help="Critique desktop and mobile screenshots against references and tokens.")
    p.add_argument("--root", default=".", help="Project root directory")
    p.add_argument("--desktop", required=True, help="Desktop screenshot PNG")
    p.add_argument("--mobile", required=True, help="Mobile screenshot PNG")
    p.add_argument("--ref", action="append", default=[], help="Optional Mobbin/design reference PNG (repeatable)")
    p.add_argument("--direction", default=None, help="Path to design/direction.md")
    p.add_argument("--tokens", default=None, help="Path to design/tokens.css")
    p.add_argument("--model", default=None, help=f"Vision model ID (default: {DEFAULT_MODEL})")
    p.add_argument("--fallback", default=None, help="Fallback vision model ID if primary quota is exhausted")
    p.add_argument("--builder-model", default=None, help="Builder model ID (blocked from self-review)")
    p.add_argument("--timeout", type=int, default=180)
    p.add_argument("--out", default=None, help="Output JSON path (also writes companion .md brief)")

    args = parser.parse_args(argv)
    res = critique(
        root=args.root,
        desktop=args.desktop,
        mobile=args.mobile,
        refs=args.ref,
        direction=args.direction,
        tokens=args.tokens,
        model=args.model,
        fallback_model=args.fallback,
        builder_model=args.builder_model,
        timeout=args.timeout,
        out_path=args.out,
    )
    print(json.dumps(res, indent=2, ensure_ascii=False))
    return res["exit"]


if __name__ == "__main__":
    sys.exit(main())
