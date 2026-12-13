import json
import pathlib
import shutil
import subprocess
import sys
import tempfile
import unittest

import review_stage
import visual_refine

PIPELINE_ROOT = pathlib.Path(__file__).resolve().parents[1]
UI_LINT = PIPELINE_ROOT / "scripts" / "ui_lint.py"

VALID_DIRECTION = """# Design direction: Sample

## Direction
Warm Editorial Ledger — calm, structured, high contrast.

## Palette
- Surface: `#F7F4EE`
- Card: `#FFFFFF`
- Text: `#1B2320`
- Accent: `#1D5B47`
- Secondary: `#5F6C66`
- Border: `#DDD6C7`

## Fonts
- Display: `Fraunces`
- Text: `Plus Jakarta Sans`

## Layout archetype
Two-column sticky summary and scrollable item ledger on desktop, single column at 390px.

## Signature element
A split packing ledger that pins the tally beside the live item rows.

## Why this fits
Travellers checking items fast need clear hierarchy and zero horizontal sprawl.

## What this is not
- Not a dark neon dashboard
- Not a generic three-column landing page
"""

VALID_TOKENS = """
:root {
  --bg-canvas: #F7F4EE;
  --bg-surface: #FFFFFF;
  --border-subtle: #DDD6C7;
  --text-primary: #1B2320;
  --text-muted: #5F6C66;
  --accent-primary: #1D5B47;
  --font-display: 'Fraunces', Georgia, serif;
  --font-body: 'Plus Jakarta Sans', sans-serif;
  --radius-md: 10px;
}
"""


class VisualRefineAndTokenLintTest(unittest.TestCase):
    def _make_project(self, files):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = pathlib.Path(tmp.name)
        for rel, content in files.items():
            path = root / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            if isinstance(content, bytes):
                path.write_bytes(content)
            else:
                path.write_text(content, encoding="utf-8")
        return root

    def test_critique_passes_only_when_commercial_and_zero_high_defects(self):
        png = visual_refine.PNG_SIG + b"stub"
        root = self._make_project({
            "desktop.png": png,
            "mobile.png": png,
            "ref.png": png,
            "design/direction.md": VALID_DIRECTION,
            "design/tokens.css": VALID_TOKENS,
        })
        out_json = root / "evidence/visual-refine/round-01.json"

        res_ok = visual_refine.critique(
            root=root,
            desktop=root / "desktop.png",
            mobile=root / "mobile.png",
            refs=[root / "ref.png"],
            model="vultr/mimo-v2.6-pro",
            builder_model="vultr/glm-5.3-flash",
            out_path=out_json,
            call=lambda *_a, **_k: {
                "grade": "commercial",
                "pass": True,
                "summary": "Clean two-column hierarchy matching reference.",
                "defects": [],
            },
        )
        self.assertEqual(res_ok["exit"], 0)
        self.assertTrue(out_json.is_file())
        self.assertTrue(out_json.with_suffix(".md").is_file())

    def test_critique_overrides_generous_pass_when_grade_not_commercial_or_high_defect(self):
        png = visual_refine.PNG_SIG + b"stub"
        root = self._make_project({"desktop.png": png, "mobile.png": png})
        out_json = root / "evidence/round-01.json"

        # Case 1: passable + pass=True -> overridden to exit 1
        res_passable = visual_refine.critique(
            root=root,
            desktop=root / "desktop.png",
            mobile=root / "mobile.png",
            out_path=out_json,
            call=lambda *_a, **_k: {
                "grade": "passable",
                "pass": True,
                "summary": "Reads like a phone mock-up on desktop.",
                "defects": [
                    {
                        "severity": "medium",
                        "viewport": "desktop",
                        "area": "Main shell",
                        "observed": "Margins occupy 60% of viewport.",
                        "fix_css": ".shell { max-width: 1040px; display: grid; grid-template-columns: 320px 1fr; }",
                    }
                ],
            },
        )
        self.assertEqual(res_passable["exit"], 1)
        self.assertFalse(res_passable["effective_pass"])
        brief_txt = out_json.with_suffix(".md").read_text(encoding="utf-8")
        self.assertIn("max-width: 1040px", brief_txt)

        # Case 2: commercial + pass=True + high defect -> overridden to exit 1
        res_high = visual_refine.critique(
            root=root,
            desktop=root / "desktop.png",
            mobile=root / "mobile.png",
            call=lambda *_a, **_k: {
                "grade": "commercial",
                "pass": True,
                "summary": "Sticky footer clips list rows.",
                "defects": [
                    {
                        "severity": "high",
                        "viewport": "both",
                        "area": "Bottom CTA",
                        "observed": "Covers third item row.",
                        "fix_css": ".list { padding-bottom: 120px; }",
                    }
                ],
            },
        )
        self.assertEqual(res_high["exit"], 1)

    def test_critique_blocks_self_review_and_missing_png(self):
        png = visual_refine.PNG_SIG + b"stub"
        root = self._make_project({"desktop.png": png, "mobile.png": png})

        res_self = visual_refine.critique(
            root=root,
            desktop=root / "desktop.png",
            mobile=root / "mobile.png",
            model="vultr/mimo-v2.6-pro",
            builder_model="vultr/mimo-v2.6-pro",
        )
        self.assertEqual(res_self["exit"], 2)

        res_missing = visual_refine.critique(
            root=root,
            desktop=root / "missing.png",
            mobile=root / "mobile.png",
        )
        self.assertEqual(res_missing["exit"], 2)

    def test_critique_converts_webp_reference_to_png_and_rejects_corrupt_bytes(self):
        ffmpeg = shutil.which("ffmpeg")
        if not ffmpeg:
            self.skipTest("ffmpeg not installed")
        png = visual_refine.PNG_SIG + b"stub"
        root = self._make_project({
            "desktop.png": png,
            "mobile.png": png,
            "corrupt.png": b"not-an-image",
        })
        webp_ref = root / "mobbin-primary.png"  # intentionally .png name with WebP payload
        gen = subprocess.run(
            [ffmpeg, "-loglevel", "error", "-y", "-f", "lavfi", "-i", "color=c=red:s=8x8", "-frames:v", "1", "-f", "webp", str(webp_ref)],
            capture_output=True, text=True, check=False,
        )
        if gen.returncode != 0:
            self.skipTest(f"ffmpeg webp muxer unavailable: {gen.stderr}")

        seen_images = {}
        def fake_call(_m, _p, _t, _o, images=None):
            seen_images.update(images or {})
            return {
                "grade": "commercial",
                "pass": True,
                "summary": "Clean.",
                "defects": [],
            }

        res_ok = visual_refine.critique(
            root=root,
            desktop=root / "desktop.png",
            mobile=root / "mobile.png",
            refs=[webp_ref],
            call=fake_call,
        )
        self.assertEqual(res_ok["exit"], 0, res_ok)
        self.assertTrue(seen_images["reference1"].startswith(visual_refine.PNG_SIG))

        res_bad = visual_refine.critique(
            root=root,
            desktop=root / "desktop.png",
            mobile=root / "mobile.png",
            refs=[root / "corrupt.png"],
        )
        self.assertEqual(res_bad["exit"], 2)

    def test_critique_falls_back_when_primary_quota_exhausted(self):
        png = visual_refine.PNG_SIG + b"stub"
        root = self._make_project({
            "desktop.png": png,
            "mobile.png": png,
            "project/config.json": json.dumps({"fallback_vision_model": "respan/gpt-5.4"}),
        })
        seen = []

        def fake_call(model, *_args):
            seen.append(model)
            if model == "vultr/mimo-v2.6-pro":
                raise review_stage.ModelUnavailable("quota exhausted")
            return {"grade": "commercial", "pass": True, "summary": "Clean.", "defects": []}

        res = visual_refine.critique(
            root=root,
            desktop=root / "desktop.png",
            mobile=root / "mobile.png",
            model="vultr/mimo-v2.6-pro",
            call=fake_call,
        )
        self.assertEqual(res["exit"], 0)
        self.assertEqual(res["model"], "respan/gpt-5.4")
        self.assertIn("respan/gpt-5.4", res.get("fallback_reason", ""))
        self.assertEqual(seen, ["vultr/mimo-v2.6-pro", "respan/gpt-5.4"])

    def test_ui_lint_enforces_tokens_css_and_usage(self):
        # Missing required tokens
        bad_tokens_root = self._make_project({
            "design/direction.md": VALID_DIRECTION,
            "design/tokens.css": ":root { --bg-canvas: #F7F4EE; }\n",
            "src/styles.css": "body { font-family: 'Plus Jakarta Sans', sans-serif; background: var(--bg-canvas); }\n",
        })
        r1 = subprocess.run([sys.executable, str(UI_LINT), "--root", str(bad_tokens_root)], capture_output=True, text=True, check=False)
        self.assertEqual(r1.returncode, 1, r1.stdout)
        self.assertIn("missing required tokens", r1.stdout)

        # Tokens defined but ignored in source files
        unused_tokens_root = self._make_project({
            "design/direction.md": VALID_DIRECTION,
            "design/tokens.css": VALID_TOKENS,
            "src/styles.css": "body { font-family: 'Plus Jakarta Sans', sans-serif; background: #fff; }\n",
        })
        r2 = subprocess.run([sys.executable, str(UI_LINT), "--root", str(unused_tokens_root)], capture_output=True, text=True, check=False)
        self.assertEqual(r2.returncode, 1, r2.stdout)
        self.assertIn("references var(--", r2.stdout)

        # Valid tokens + wired source files pass
        ok_root = self._make_project({
            "design/direction.md": VALID_DIRECTION,
            "design/tokens.css": VALID_TOKENS,
            "src/styles.css": "body { font-family: var(--font-body); background: var(--bg-canvas); color: var(--text-primary); }\n",
        })
        r3 = subprocess.run([sys.executable, str(UI_LINT), "--root", str(ok_root)], capture_output=True, text=True, check=False)
        self.assertEqual(r3.returncode, 0, r3.stdout)


if __name__ == "__main__":
    unittest.main()
