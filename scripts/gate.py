#!/usr/bin/env python3
"""Stage gates. A stage is finished when its gate exits 0, not when the agent says so.

    python3 scripts/gate.py <stage>        run one gate (0..7)
    python3 scripts/gate.py status         run all gates, print a table
    python3 scripts/gate.py <stage> --json machine-readable output
    python3 scripts/gate.py slice-review-digest  identify the current slice review inputs

Exit codes:
    0   all checks passed
    1   at least one check failed (the output says exactly which and why)
    10  automated checks passed, waiting on a human decision (see STATE.md)

Run from the hackathon project folder. Standard library only.
"""
import hashlib
import json
import os
import re
import struct
import subprocess
import sys
import time
from datetime import datetime, timezone

ROOT = os.getcwd()
QUICK = False  # set by `status`: skip builds, probes and command evidence
HERE = os.path.dirname(os.path.abspath(__file__))
PLACEHOLDER = re.compile(r"\{\{|\bTBD\b|\bTODO\b(?!\(human\))|lorem ipsum|<fill[ -]?in>", re.I)
SLICE_REVIEW_INPUTS = (
    "project/brief.md", "project/spec.md", "design/direction.md",
    "design/ux-contract.md", "contracts/slice.md",
)
SLICE_VALUE_FIELDS = (
    "current workflow", "representative case", "required capabilities",
    "observable payoff", "next use or one-off payoff",
)

# ----------------------------------------------------------------------------- helpers


def p(*parts):
    return os.path.join(ROOT, *parts)


def read(path, default=""):
    try:
        with open(path, encoding="utf-8", errors="ignore") as f:
            return f.read()
    except OSError:
        return default


def config():
    try:
        return json.loads(read(p("project", "config.json"), "{}") or "{}")
    except json.JSONDecodeError:
        return {}


def kv(text):
    """Parse `- key: value` or `key: value` lines into a lowercase dict."""
    out = {}
    for line in text.splitlines():
        m = re.match(r"^\s*(?:[-*]\s*)?([A-Za-z][A-Za-z0-9 _/()-]{1,40}?)\s*:\s*(.*)$", line)
        if m:
            out.setdefault(m.group(1).strip().lower(), m.group(2).strip())
    return out


def section(text, heading):
    """Body of the first `## heading` (prefix match, case-insensitive) up to the next `## `."""
    pat = re.compile(r"^##\s+" + re.escape(heading) + r".*$", re.I | re.M)
    m = pat.search(text)
    if not m:
        return None
    rest = text[m.end():]
    n = re.search(r"^##\s+", rest, re.M)
    return rest[: n.start()] if n else rest


def state():
    return kv(read(p("STATE.md")))


class Gate:
    def __init__(self, stage, title):
        self.stage, self.title = stage, title
        self.checks = []  # (ok, name, detail)
        self.human = []  # pending human decisions

    def check(self, ok, name, detail=""):
        self.checks.append((bool(ok), name, detail if not ok else (detail or "")))
        return bool(ok)

    def need_human(self, ok, what):
        if not ok:
            self.human.append(what)

    def exists(self, rel, min_chars=1):
        txt = read(p(rel))
        return self.check(len(txt.strip()) >= min_chars, f"{rel} exists", f"missing or shorter than {min_chars} chars")

    def clean(self, rel):
        txt = read(p(rel))
        bad = PLACEHOLDER.search(txt)
        return self.check(not bad, f"{rel} has no placeholders", f"found '{bad.group(0)}'" if bad else "")

    @property
    def failed(self):
        return [c for c in self.checks if not c[0]]

    def exit_code(self):
        if self.failed:
            return 1
        return 10 if self.human else 0


def run(cmd, timeout=600, cwd=None):
    try:
        r = subprocess.run(cmd, shell=True, cwd=cwd or ROOT, capture_output=True, text=True, timeout=timeout)
        return r.returncode, (r.stdout + r.stderr)[-1500:]
    except subprocess.TimeoutExpired:
        return 124, "timed out"


def http_ok(url):
    code, out = run(f'curl -sL -m 25 -o /dev/null -w "%{{http_code}}" -A "Mozilla/5.0" "{url}"', 40)
    return out.strip() == "200", out.strip()


def mp4_info(path):
    """Duration (s) and size (w,h) of an MP4 via its moov/mvhd + tkhd boxes. No ffprobe needed."""
    try:
        data = open(path, "rb").read()
    except OSError:
        return None

    def boxes(buf, start=0, end=None):
        end = len(buf) if end is None else end
        i = start
        while i + 8 <= end:
            size, typ = struct.unpack(">I4s", buf[i : i + 8])
            hdr = 8
            if size == 1:
                size = struct.unpack(">Q", buf[i + 8 : i + 16])[0]
                hdr = 16
            elif size == 0:
                size = end - i
            if size < hdr:
                return
            yield typ.decode("latin1"), i + hdr, i + size
            i += size

    dur = w = h = None
    for t, s, e in boxes(data):
        if t != "moov":
            continue
        for t2, s2, e2 in boxes(data, s, e):
            if t2 == "mvhd":
                ver = data[s2]
                if ver == 1:
                    ts, d = struct.unpack(">IQ", data[s2 + 20 : s2 + 32])
                else:
                    ts, d = struct.unpack(">II", data[s2 + 12 : s2 + 20])
                dur = d / ts if ts else None
            elif t2 == "trak":
                for t3, s3, e3 in boxes(data, s2, e2):
                    if t3 == "tkhd":
                        ver = data[s3]
                        off = s3 + (88 if ver == 1 else 76)
                        tw, th = struct.unpack(">II", data[off : off + 8])
                        if (tw >> 16) and (th >> 16):
                            w, h = tw >> 16, th >> 16
    return {"duration": dur, "width": w, "height": h, "bytes": len(data)}


def evaluations():
    """Parse evaluation/*.md reports into dicts."""
    d = p("evaluation")
    out = []
    if not os.path.isdir(d):
        return out
    for name in sorted(os.listdir(d)):
        if not name.endswith(".md") or name in ("bugs.md", "fixtures.md", "fixture-results.md"):
            continue
        txt = read(os.path.join(d, name))
        meta = kv(txt[:2500])
        scores = {k: int(v) for k, v in re.findall(r"(\w+)\s*=\s*(\d)", meta.get("scores", ""))}
        evid = [x for x in re.findall(r"[\w./-]+\.(?:png|jpg|jpeg|webm|json|mp4|txt)", txt) if os.path.exists(p(x))]
        out.append(
            {
                "file": name,
                "contract": meta.get("contract", ""),
                "verdict": meta.get("verdict", "").upper(),
                "product use": meta.get("product use", "").upper(),
                "scores": scores,
                "p0": int(re.sub(r"\D", "", meta.get("p0", "") or "") or 99),
                "p1": int(re.sub(r"\D", "", meta.get("p1", "") or "") or 99),
                "stranger": meta.get("stranger_test", "").upper(),
                "builder": meta.get("builder_model", ""),
                "evaluator": meta.get("evaluator_model", ""),
                "evidence": sorted(set(evid)),
                "mtime": os.path.getmtime(os.path.join(d, name)),
            }
        )
    return out


MIN_SCORES = {"function": 4, "clarity": 4, "truth": 4, "design": 3, "originality": 3, "craft": 3}


def eval_passes(g, ev, label):
    ok = ev["verdict"] == "PASS"
    g.check(ok, f"{label}: evaluator verdict is PASS", f"{ev['file']} says '{ev['verdict'] or 'missing'}'")
    low = {k: ev["scores"].get(k, 0) for k, v in MIN_SCORES.items() if ev["scores"].get(k, 0) < v}
    g.check(not low, f"{label}: scores meet thresholds {MIN_SCORES}", f"below threshold: {low}")
    g.check(ev["p0"] == 0 and ev["p1"] == 0, f"{label}: zero open P0/P1 bugs", f"p0={ev['p0']} p1={ev['p1']}")
    g.check(len(ev["evidence"]) >= 3, f"{label}: report cites at least 3 existing evidence files", f"found {len(ev['evidence'])}")


# ----------------------------------------------------------------------------- gates

RUBRIC_SECTIONS = [
    "Hackathon", "Deadline", "Eligibility", "Tracks", "Judging criteria", "Required artifacts",
    "Sponsor requirements", "Video requirements", "Disqualifiers", "Bonus", "Chosen track",
]


def gate0():
    g = Gate(0, "Intake: rules and rubric")
    g.exists("project/devpost/overview.txt", 1500)
    g.exists("project/devpost/rules.txt", 1500)
    rub = read(p("project", "rubric.md"))
    g.check(len(rub) > 800, "project/rubric.md written", "missing or too short")
    for s in RUBRIC_SECTIONS:
        body = section(rub, s)
        g.check(body is not None and len(body.strip()) >= 20, f"rubric section '{s}'", "missing or empty")
    crit = section(rub, "Judging criteria") or ""
    n = len(re.findall(r"^\s*(?:[-*]|\d+\.|\|)", crit, re.M))
    g.check(n >= 3, "rubric lists at least 3 judging criteria", f"found {n}")
    g.clean("project/rubric.md")
    cfg = config()
    g.check(bool(cfg.get("deadline_iso")), "project/config.json has deadline_iso", "fill it from the rubric")
    try:
        datetime.fromisoformat(cfg.get("deadline_iso", "").replace("Z", "+00:00"))
        g.check(True, "deadline_iso parses")
    except ValueError:
        g.check(False, "deadline_iso parses", f"got {cfg.get('deadline_iso')!r}, use ISO 8601 with timezone")
    g.check(isinstance(cfg.get("required_paths"), list), "config.required_paths is a list", "e.g. [\"LICENSE\", \".kiro\"]")
    g.check(bool(cfg.get("video_max_seconds")), "config.video_max_seconds set")
    g.need_human(state().get("human_confirmed_eligible") == "yes", "Confirm you are eligible (country, age, team rules). Set `human_confirmed_eligible: yes` in STATE.md.")
    return g


def gate1():
    g = Gate(1, "Idea selection")
    ideas = read(p("project", "ideas.md"))
    evidence_first = config().get("idea_selection") == "evidence-first"
    offered = {}
    if evidence_first:
        offered = evidence_first_ideas(g, ideas)
    else:
        blocks = re.split(r"^##\s+Idea\b.*$", ideas, flags=re.M | re.I)[1:]
        g.check(len(blocks) >= 3, "ideas.md has at least 3 candidate ideas", f"found {len(blocks)}")
        need = ["user", "problem", "today they", "existing alternatives", "hook", "why ours is better", "core flow",
                "feasibility", "rubric fit", "crowding", "kill criterion"]
        for i, b in enumerate(blocks, 1):
            keys = " ".join(kv(b).keys())
            miss = [n for n in need if n not in keys]
            g.check(not miss, f"idea {i} has all fields", f"missing: {', '.join(miss)}")
            g.check(bool(re.search(r"https?://", b)), f"idea {i} cites at least one URL")
        g.check(section(ideas, "Recommendation") is not None, "ideas.md has a Recommendation")
    g.clean("project/ideas.md")
    st = state()
    chosen = st.get("human_approved_idea") == "yes"
    if evidence_first and not offered:
        g.check(not chosen, "no idea can be approved without a shortlist")
        g.need_human(False, "No idea cleared the evidence and product review. Start a new discovery round or stop.")
        return g
    g.need_human(chosen, "Pick one idea. Write it to project/brief.md and set `human_approved_idea: yes` in STATE.md.")
    if chosen:
        b = kv(read(p("project", "brief.md")))
        if evidence_first:
            g.check(b.get("selected idea id", "").upper() in offered,
                    "brief identifies an independently supported idea on the shortlist")
        pitch = b.get("one-sentence pitch", "")
        g.check(0 < len(pitch.split()) <= 25, "brief: one-sentence pitch is 1-25 words", f"{len(pitch.split())} words")
        for k in ("primary user", "problem", "core flow", "instant demo path"):
            g.check(bool(b.get(k)), f"brief: '{k}' filled")
        oos = section(read(p("project", "brief.md")), "Out of scope") or ""
        g.check(len(re.findall(r"^\s*[-*]", oos, re.M)) >= 3, "brief: at least 3 out-of-scope items", "cut scope in writing")
        g.clean("project/brief.md")
    return g


def evidence_first_ideas(g, ideas):
    def idea_sections(text):
        sections = re.split(r"^##[ \t]+", text, flags=re.M)[1:]
        matches = []
        for block in sections:
            heading, _, body = block.partition("\n")
            match = re.fullmatch(r"Idea\s+([A-Z0-9]+)(?::\s*\S.*)?", heading.strip(), re.I)
            if match:
                matches.append((match[1].upper(), kv(body)))
        return matches

    blocks = idea_sections(ideas)
    offered = dict(blocks)
    g.check(len(blocks) == len(offered), "idea IDs are unique")
    decision = kv(section(ideas, "Recommendation") or "").get("decision", "").lower()
    g.check(decision == ("shortlist" if offered else "no recommendation"),
            "the recommendation decision matches the shortlist")
    search = section(ideas, "Search and rejections") or ""
    g.check(bool(re.search(r"https?://", search)), "discovery and rejections cite public evidence")
    review = read(p("evaluation", "idea-cross-check.md"))
    g.check(bool(re.search(r"https?://", review)), "independent idea review cites public evidence")
    g.clean("evaluation/idea-cross-check.md")
    reviews = idea_sections(review)
    reviewed = dict(reviews)
    g.check(len(reviews) == len(reviewed), "independent review idea IDs are unique")
    fields = ("user", "problem", "first-hand evidence", "today they", "best alternative", "reason to switch",
              "try-it moment", "core flow", "feasibility", "rubric fit", "kill criterion")
    for idea_id, values in blocks:
        missing = [key for key in fields if not values.get(key)]
        g.check(not missing, f"idea {idea_id} has all evidence fields", f"missing: {', '.join(missing)}")
        g.check(bool(re.search(r"https?://", values.get("first-hand evidence", ""))),
                f"idea {idea_id} cites first-hand evidence")
        g.check(reviewed.get(idea_id, {}).get("verdict", "").lower() == "supported",
                f"idea {idea_id} is supported by the independent review")
    if not offered:
        g.check(bool(re.search(r"https?://", section(review, "Search and rejections") or "")),
                "independent review documents why no idea advanced")
    return offered


def slice_review_digest():
    inputs = {}
    for path in SLICE_REVIEW_INPUTS:
        content = read(p(path))
        if not content.strip():
            raise ValueError(f"Missing slice review input: {path}")
        if path == "contracts/slice.md":
            # Evaluators mark completed checks after the build.
            content = re.sub(r"^([ \t]*- \[)[xX](\])", r"\1 \2", content, flags=re.M)
        inputs[path] = content
    return hashlib.sha256(json.dumps(inputs, sort_keys=True).encode()).hexdigest()


def check_slice_contract_review(g):
    path = "evaluation/contract-review-slice.md"
    report = read(p(path))
    meta = kv(report)
    g.check(meta.get("contract") == "contract-review-slice" and meta.get("verdict") == "PASS"
            and meta.get("product value") == "PASS",
            "independent slice contract review approves product value",
            f"run /hack-review contract slice and resolve any product-value findings in {path}")
    try:
        digest = slice_review_digest()
    except ValueError as error:
        g.check(False, "slice review matches the current brief and contract", str(error))
    else:
        g.check(meta.get("reviewed slice digest") == digest,
                "slice review matches the current brief and contract",
                "run /hack-review contract slice again for the current inputs")
    for rel, body in (
        ("project/spec.md", section(read(p("project/spec.md")), "Product value")),
        (path, section(report, "Product value findings")),
    ):
        fields = kv(body or "")
        missing = [key for key in SLICE_VALUE_FIELDS if not fields.get(key) or PLACEHOLDER.search(fields[key])]
        g.check(not missing, f"{rel} records the product-use case", f"missing: {', '.join(missing)}")
    coverage = kv(section(report, "Product value findings") or "").get("contract coverage", "")
    g.check(bool(coverage) and not PLACEHOLDER.search(coverage),
            "independent review maps the useful task to contract checks",
            f"record which checks exercise the real workflow in {path}")


def gate2():
    g = Gate(2, "Spec, design direction and slice contract")
    g.exists("project/spec.md", 600)
    d = read(p("design", "direction.md"))
    g.check(len(d) > 500, "design/direction.md written")
    for s in ("Direction", "Palette", "Fonts", "Layout archetype", "Signature element", "Why this fits", "What this is not"):
        body = section(d, s)
        g.check(body is not None and len(body.strip()) >= 15, f"direction section '{s}'", "missing or empty")
    mine = read(p("taste", "mine", "mine.md"))
    n_refs = len(re.findall(r"^\s*-\s+\S.*\|\s*Likes:", mine, re.M | re.I))
    g.check(n_refs >= 3, "taste/mine/mine.md has at least 3 references with a 'Likes:' note", f"found {n_refs}; ask the human for 3 screenshots or URLs they find beautiful")
    pal = re.findall(r"#[0-9a-fA-F]{6}\b", section(d, "Palette") or "")
    g.check(len(set(pal)) >= 5, "palette has at least 5 distinct hex colours", f"found {len(set(pal))}")
    g.check(os.path.isdir(p("design", "references")) and len(os.listdir(p("design", "references"))) >= 2,
            "design/references has at least 2 reference captures", "save screenshots or notes of 2+ real products")
    code, out = run(f'python3 "{os.path.join(HERE, "ui_lint.py")}" --design-only', 60)
    g.check(code == 0, "design direction passes the slop lint", out.strip()[-600:])
    ux = read(p("design", "ux-contract.md"))
    for s in ("Screens", "First 30 seconds", "Plain-language glossary", "States", "Stranger test"):
        body = section(ux, s)
        g.check(body is not None and len(body.strip()) >= 30, f"ux-contract section '{s}'", "missing or empty")
    g.clean("design/ux-contract.md")
    sc = read(p("contracts", "slice.md"))
    boxes = re.findall(r"^\s*- \[[ x]\] .{12,}", sc, re.M)
    g.check(len(boxes) >= 6, "contracts/slice.md has at least 6 testable checks", f"found {len(boxes)}")
    g.check("given" in sc.lower() and "then" in sc.lower(), "slice contract phrased as Given/When/Then")
    cfg = config()
    if cfg.get("sponsor_tech"):
        g.exists("project/sponsor-usage.md", 200)
    g.clean("contracts/slice.md")
    check_slice_contract_review(g)
    return g


def probe_live(g, label="live URL"):
    cfg = config()
    url = cfg.get("live_url", "")
    if not g.check(bool(url), "config.live_url is set", "deploy first and record the public URL"):
        return
    if QUICK:
        return
    ok, code = http_ok(url)
    g.check(ok, f"{label} returns HTTP 200", f"got {code}")
    if ok:
        rc, out = run(f'node "{os.path.join(HERE, "browser", "probe.mjs")}" "{url}" --out evidence/probe', 180)
        g.check(rc == 0, "browser probe passes (no console errors, readable text, no mobile overflow)", out.strip()[-900:])
        explore_script = os.path.join(HERE, "browser", "explore.mjs")
        if rc == 0 and os.path.isfile(explore_script) and not cfg.get("skip_explore"):
            erc, eout = run(f'node "{explore_script}" "{url}" --out evidence/explore --seed 42 --steps 20', 180)
            g.check(erc == 0, "browser state explorer passes (no crashes, error literals, or mobile overflow)", eout.strip()[-900:])


def lint(g):
    code, out = run(f'python3 "{os.path.join(HERE, "ui_lint.py")}"', 120)
    g.check(code == 0 and "no UI source files" not in out, "UI slop lint passes", out.strip()[-900:])


def code_quality(g, run_build=True, run_test=True):
    cfg = config()
    res = subprocess.run(
        [sys.executable, os.path.join(HERE, "code_lint.py"), "--root", ROOT],
        cwd=ROOT, capture_output=True, text=True, timeout=180, check=False,
    )
    out = (res.stdout + ("\n" + res.stderr if res.stderr else "")).strip()
    if res.returncode == 2:
        g.check(False, "code lint passes", f"blocked: {out[-900:]}")
    else:
        g.check(res.returncode == 0, "code lint passes", out[-900:])
    if QUICK:
        return
    app_cwd = p(cfg.get("app_dir", "."))
    for qcmd in cfg.get("quality_commands") or []:
        if isinstance(qcmd, str) and qcmd.strip():
            rc, qout = run(qcmd, 300, cwd=app_cwd)
            g.check(rc == 0, f"quality command passes ({qcmd})", qout[-600:])
    if run_build and cfg.get("build"):
        rc, bout = run(cfg["build"], 900, cwd=app_cwd)
        g.check(rc == 0, f"build passes ({cfg['build']})", bout[-600:])
    if run_test and cfg.get("test"):
        rc, tout = run(cfg["test"], 900, cwd=app_cwd)
        g.check(rc == 0, f"tests pass ({cfg['test']})", tout[-600:])


def check_slice_visual_review(g):
    cfg = config()
    if cfg.get("review_profile") != "vultr":
        return
    review_path = None
    explicit = cfg.get("slice_review_result")
    if explicit:
        review_path = p(explicit)
    else:
        review_dir = p("evidence", "review")
        if os.path.isdir(review_dir):
            attempts = sorted(
                d for d in os.listdir(review_dir)
                if d.startswith("slice-attempt-") and os.path.isfile(os.path.join(review_dir, d, "result.json"))
            )
            if attempts:
                review_path = os.path.join(review_dir, attempts[-1], "result.json")
    if not review_path or not os.path.isfile(review_path):
        return
    try:
        data = json.loads(read(review_path, "{}") or "{}")
    except json.JSONDecodeError as err:
        g.check(False, "slice review result JSON parses", str(err))
        return
    winner = data.get("winner", "")
    passed = data.get("status") == "passed" and bool(winner)
    g.check(passed, "slice review result passed with a winner",
            f"{os.path.relpath(review_path, ROOT)} has status={data.get('status')!r}")
    if passed:
        visual_ok = any(
            r.get("candidate") == winner
            and r.get("verdict") == "PASS"
            and (
                any(str(ev).startswith("image") for ev in (r.get("evidence") or []))
                or "visual" in str(r.get("criteria", "")).lower()
                or "screenshot" in str(r.get("criteria", "")).lower()
            )
            for r in (data.get("reviews") or [])
        )
        g.check(visual_ok, "selected slice has a PASS visual specialist review",
                f"winner {winner!r} lacks a passing visual specialist entry in {os.path.relpath(review_path, ROOT)}")
    recorded_digest = data.get("reviewed_slice_digest") or data.get("artifact_digest")
    if recorded_digest:
        try:
            current_digest = slice_review_digest()
        except ValueError as err:
            g.check(False, "slice review digest matches current artifacts", str(err))
        else:
            g.check(recorded_digest == current_digest, "slice review digest matches current artifacts",
                    "stale slice review result; rerun review after editing artifacts")


def claims(g):
    if QUICK:
        return
    code, out = run(f'python3 "{os.path.join(HERE, "audit_claims.py")}"', 300)
    g.check(code == 0, "claims audit passes (every public claim has evidence)", out.strip()[-1200:])


def gate3():
    g = Gate(3, "Vertical slice")
    check_slice_contract_review(g)
    check_slice_visual_review(g)
    if config().get("review_profile") == "vultr":
        from benchmark_ux import check_retest, load
        from pathlib import Path

        directory = Path(p("evidence", "ux-benchmark"))
        try:
            check_retest(load(directory / "baseline.json"), load(directory / "retest.json"))
        except (KeyError, OSError, TypeError, ValueError) as error:
            g.check(False, "competitor UX benchmark and retest recorded",
                    f"run pipeline/variants/competitor-ux-benchmark.md: {error}")
        else:
            g.check(True, "competitor UX benchmark and retest recorded")
    code_quality(g)
    probe_live(g)
    lint(g)
    evs = [e for e in evaluations() if e["contract"] == "slice"]
    if g.check(bool(evs), "an independent evaluation of the slice exists", "run /hack-review slice"):
        eval_passes(g, evs[-1], "slice evaluation")
        g.check(evs[-1]["product use"] == "PASS", "independent evaluation verified the product-use task",
                "run the approved representative case on the live build and record the observed payoff")
    g.exists("evidence/slice/notes.md", 100)
    g.need_human(state().get("human_approved_slice") == "yes",
                 "Open the live URL yourself. If you would not show it to a friend, say what is wrong. Otherwise set `human_approved_slice: yes` in STATE.md.")
    return g


def gate4():
    g = Gate(4, "Build-out")
    contracts = [f for f in sorted(os.listdir(p("contracts"))) if f.endswith(".md")] if os.path.isdir(p("contracts")) else []
    g.check(len(contracts) >= 1, "contracts/ has at least one contract")
    evs = evaluations()
    for c in contracts:
        stem = c[:-3]
        mine = [e for e in evs if e["contract"] == stem]
        if g.check(bool(mine), f"contract '{stem}' has an evaluation", "not evaluated yet"):
            eval_passes(g, mine[-1], f"contract '{stem}'")
        txt = read(p("contracts", c))
        open_boxes = re.findall(r"^\s*- \[ \] .+", txt, re.M)
        g.check(not open_boxes, f"contract '{stem}' has no unchecked items", f"{len(open_boxes)} open: {open_boxes[:2]}")
    code_quality(g)
    probe_live(g)
    lint(g)
    claims(g)
    return g


def gate5():
    g = Gate(5, "Independent review")
    evs = [e for e in evaluations() if e["contract"] == "final"]
    if g.check(bool(evs), "a final evaluation exists", "run /hack-review final in a fresh session"):
        e = evs[-1]
        eval_passes(g, e, "final evaluation")
        g.check(e["stranger"] == "PASS", "stranger test PASS", f"got '{e['stranger'] or 'missing'}'")
        if e["builder"] and e["evaluator"] and e["builder"] == e["evaluator"]:
            g.check(True, "NOTE: evaluator and builder used the same model", "consider a different model for the final review")
    bugs = read(p("evaluation", "bugs.md"))
    open_hi = re.findall(r"^\s*- \[ \]\s*(P0|P1)\b.*$", bugs, re.M)
    g.check(not open_hi, "no open P0/P1 in evaluation/bugs.md", f"{len(open_hi)} open")
    fc = {}
    try:
        fc = json.loads(read(p("evidence", "fresh-clone.json"), "{}") or "{}")
    except json.JSONDecodeError:
        pass
    head = run("git rev-parse HEAD")[1].strip()
    g.check(fc.get("status") == "ok", "fresh-clone test passed", "run scripts/fresh_clone_test.sh")
    g.check(fc.get("commit") == head and bool(head), "fresh-clone test ran on the current commit", f"tested {fc.get('commit', 'none')[:8]}, HEAD is {head[:8]}")
    if config().get("processes_user_input"):
        fx = read(p("evaluation", "fixtures.md"))
        n = len(re.findall(r"^\s*(?:[-*]|\d+\.)\s*\*?\*?case", fx, re.M | re.I))
        g.check(n >= 5, "at least 5 real-input fixtures defined", f"found {n}")
        g.check("negative" in fx.lower() or "edge" in fx.lower(), "fixtures include a negative or edge case")
        g.check(bool(re.search(r"https?://", fx)), "fixtures cite public sources")
        res = read(p("evaluation", "fixture-results.md"))
        rows = len(re.findall(r"^\|\s*case", res, re.M | re.I))
        g.check(rows == n and n > 0, "every fixture has a recorded result (failures included)", f"{rows} results for {n} fixtures")
    code_quality(g)
    claims(g)
    lint(g)
    return g


def gate6():
    g = Gate(6, "Demo video")
    cfg = config()
    mx = int(cfg.get("video_max_seconds") or 180)
    sb = read(p("demo", "storyboard.md"))
    rows = []
    for m in re.finditer(r"^\|\s*(\d+(?:\.\d+)?)\s*\|\s*(\d+(?:\.\d+)?)\s*\|\s*(live|slide|title)\s*\|", sb, re.M | re.I):
        rows.append((float(m.group(1)), float(m.group(2)), m.group(3).lower()))
    g.check(len(rows) >= 5, "storyboard has at least 5 timed rows (| start | end | live/slide/title | ...)", f"found {len(rows)}")
    if rows:
        total = max(r[1] for r in rows)
        live = sum(r[1] - r[0] for r in rows if r[2] == "live")
        live_rows = [r for r in rows if r[2] == "live"]
        g.check(total <= mx, f"storyboard fits the {mx}s limit", f"{total:.0f}s")
        g.check(total > 0 and live / total >= 0.5, "at least 50% of the video shows the real product (live)", f"{live / total * 100:.0f}% live")
        g.check(rows[0][2] != "title" or rows[0][1] <= 6, "video does not open with a long title card", "state the problem in the first seconds")
        if "preset: editorial-classic" not in sb.lower():
            g.check(bool(live_rows) and live_rows[0][0] <= 45,
                    "product-first: first live product beat starts by 45s",
                    f"first live beat at {live_rows[0][0]:.0f}s" if live_rows else "no live row")
    v = p("submission", "assets", "demo.mp4")
    info = mp4_info(v)
    if g.check(info is not None, "submission/assets/demo.mp4 exists and parses", "render the video"):
        g.check(info["duration"] is not None and info["duration"] <= mx, f"video length <= {mx}s", f"{info['duration']}")
        g.check((info["width"] or 0) >= 1280, "video is at least 1280px wide", f"{info['width']}x{info['height']}")
        g.check(info["bytes"] < 1_900_000_000, "video file under 1.9 GB")
    verify_json = p("evidence", "demo-verify", "verification.json")
    if os.path.isfile(verify_json):
        try:
            vdata = json.loads(read(verify_json, "{}") or "{}")
            failed_names = [c.get("name") for c in (vdata.get("checks") or []) if c.get("status") == "FAIL"]
            g.check(bool(vdata.get("ok")), "demo-recorder verify-demo L1 checks passed",
                    f"failed: {', '.join(failed_names) or 'see evidence/demo-verify/review-warnings.md'}")
        except json.JSONDecodeError as err:
            g.check(False, "demo-recorder verify-demo JSON parses", str(err))
    g.need_human(state().get("human_approved_demo") == "yes", "Watch the video once with sound. Set `human_approved_demo: yes` in STATE.md.")
    return g


def gate7():
    g = Gate(7, "Submission package")
    cfg = config()
    f = read(p("submission", "fields.md"))
    for s in ("Project name", "Elevator pitch", "About the project", "Built with", "Try it out", "Video", "Image gallery"):
        body = section(f, s)
        g.check(body is not None and len(body.strip()) >= 5, f"fields: '{s}'", "missing or empty")
    pitch = (section(f, "Elevator pitch") or "").strip()
    g.check(0 < len(pitch) <= 200, "elevator pitch <= 200 characters", f"{len(pitch)}")
    if cfg.get("sponsor_tech"):
        body = section(f, "How we used") or ""
        g.check(len(body.split()) >= 150, "sponsor-tool usage write-up (>=150 words)", f"{len(body.split())} words")
    if cfg.get("sponsor_tech"):
        gal = (section(f, "Image gallery") or "").lower()
        g.check(any(t.lower() in gal or "spec" in gal or "hook" in gal or "steering" in gal for t in cfg["sponsor_tech"]),
                "gallery includes at least one image that shows the sponsor tool in use (caption names it)",
                "winners show the tool's specs, hooks or logs in the gallery, not only the product")
    g.exists("submission/checklist.md", 100)
    for rel in cfg.get("required_paths", []):
        g.check(os.path.exists(p(rel)), f"required path exists: {rel}", "the rules require it")
    g.check(os.path.exists(p("LICENSE")) or os.path.exists(p("LICENSE.md")), "open-source LICENSE file at repo root")
    if cfg.get("live_url"):
        ok, code = http_ok(cfg["live_url"])
        g.check(ok, "live URL reachable", code)
    if cfg.get("repo_url"):
        ok, code = http_ok(cfg["repo_url"])
        g.check(ok, "repo URL is public and reachable", code)
    g.check(len(os.listdir(p("submission", "assets"))) >= 4 if os.path.isdir(p("submission", "assets")) else False,
            "submission/assets has video, thumbnail and gallery images")
    claims(g)
    todo = re.findall(r"TODO\(human\)[^\n]*", f)
    g.need_human(not todo, f"{len(todo)} TODO(human) item(s) left in fields.md: {todo[:2]}")
    g.need_human(state().get("human_submitted") == "yes", "A human submits on Devpost, then sets `human_submitted: yes` in STATE.md.")
    return g


GATES = {0: gate0, 1: gate1, 2: gate2, 3: gate3, 4: gate4, 5: gate5, 6: gate6, 7: gate7}


def report(g, as_json):
    code = g.exit_code()
    os.makedirs(p("evidence", "gates"), exist_ok=True)
    rec = {
        "stage": g.stage, "title": g.title, "exit": code,
        "at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "failed": [{"check": n, "detail": d} for ok, n, d in g.failed],
        "human": g.human,
    }
    with open(p("evidence", "gates", f"stage-{g.stage}.json"), "w") as fh:
        json.dump(rec, fh, indent=2)
    if as_json:
        print(json.dumps(rec, indent=2))
        return code
    print(f"== Gate {g.stage}: {g.title}")
    for ok, name, detail in g.checks:
        print(f"  [{'ok' if ok else 'FAIL'}] {name}" + (f"\n         -> {detail}" if (not ok and detail) else ""))
    if g.failed:
        print(f"\nGATE {g.stage} FAILED ({len(g.failed)} check(s)). Fix these, then run the gate again. Do not move on.")
    elif g.human:
        print(f"\nGATE {g.stage}: automated checks passed. WAITING ON HUMAN:")
        for h in g.human:
            print(f"  - {h}")
        print("Stop here and tell the human what to do. Do not start the next stage.")
    else:
        print(f"\nGATE {g.stage} PASSED. Update STATE.md (stage: {g.stage + 1}) and read the next stage file.")
    return code


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    as_json = "--json" in sys.argv
    if not args:
        print(__doc__)
        return 2
    if args[0] == "status":
        global QUICK
        QUICK = True
        for n in sorted(GATES):
            g = GATES[n]()
            c = g.exit_code()
            label = {0: "PASS", 1: "FAIL", 10: "HUMAN"}[c]
            first = g.failed[0][1] if g.failed else (g.human[0][:70] if g.human else "")
            print(f"stage {n} {g.title:<42} {label:<6} {first}")
        return 0
    if args[0] == "slice-review-digest":
        try:
            print(slice_review_digest())
        except ValueError as error:
            print(error, file=sys.stderr)
            return 1
        return 0
    try:
        n = int(args[0])
    except ValueError:
        print(__doc__)
        return 2
    if n not in GATES:
        print("stage must be 0..7")
        return 2
    return report(GATES[n](), as_json)


if __name__ == "__main__":
    sys.exit(main())
