import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPTS))
import gate
import review_stage


class CircuitBreakerAndGate6Tests(unittest.TestCase):
    def test_model_verdict_treats_402_and_429_as_unavailable(self):
        for code in (402, 429):
            events = json.dumps({"type": "error", "error": {"data": {"statusCode": code}}})
            with self.assertRaises(review_stage.ModelUnavailable) as ctx:
                review_stage.model_verdict(events)
            self.assertEqual(ctx.exception.status_code, code)

    def test_single_mode_quota_writes_provider_errors_and_honors_exit_code(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            out = root / "out"
            out.mkdir()
            ev = root / "ev.md"
            ev.write_text("measured evidence\n")
            cfg = {
                "stage": "slice",
                "requirements": "check",
                "judges": ["vultr/qwen3.8-flash-next", "vultr/mimo-v2.6-flash"],
                "fallback": "vultr/mimo-v2.6-pro",
                "specialists": [{"criteria": "functional check", "models": ["vultr/glm-5.3-flash"]}],
                "candidates": [{"id": "a", "checks": [[sys.executable, "-c", "pass"]], "evidence": {"ev": "ev.md"}}],
            }

            def always_quota(*_a, **_kw):
                raise review_stage.ModelUnavailable("HTTP 402 insufficient credits", model="vultr/mimo-v2.6-pro", status_code=402)

            with self.assertRaises(review_stage.ModelUnavailable):
                review_stage.run_stage(cfg, root, out, single=True, call=always_quota)

            errs = json.loads((out / "provider-errors.json").read_text())
            self.assertEqual(len(errs), 1)
            self.assertEqual(errs[0]["statusCode"], 402)
            self.assertEqual(errs[0]["provider"], "vultr")

    def test_gate6_checks_product_first_and_verify_json(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "project").mkdir()
            (root / "demo").mkdir()
            (root / "evidence" / "demo-verify").mkdir(parents=True)
            (root / "project" / "config.json").write_text(json.dumps({"video_max_seconds": 180}))
            (root / "STATE.md").write_text("human_approved_demo: yes\n")

            sb_bad = "\n".join([
                "| 0 | 55 | slide | Slow intro |",
                "| 55 | 70 | live | A |",
                "| 70 | 85 | live | B |",
                "| 85 | 100 | live | C |",
                "| 100 | 115 | live | D |",
            ])
            (root / "demo" / "storyboard.md").write_text(sb_bad)
            (root / "evidence" / "demo-verify" / "verification.json").write_text(
                json.dumps({"ok": False, "checks": [{"name": "loudness_lufs", "status": "FAIL"}]})
            )

            orig_root = gate.ROOT
            try:
                gate.ROOT = str(root)
                g_bad = gate.gate6()
                failed = [name for _, name, _ in g_bad.failed]
                self.assertIn("product-first: first live product beat starts by 45s", failed)
                self.assertIn("demo-recorder verify-demo L1 checks passed", failed)

                sb_good = "\n".join([
                    "| 0 | 16 | slide | Hook |",
                    "| 16 | 45 | live | Flow 1 |",
                    "| 45 | 75 | live | Flow 2 |",
                    "| 75 | 95 | slide | Code & Proof |",
                    "| 95 | 105 | slide | Closing |",
                ])
                (root / "demo" / "storyboard.md").write_text(sb_good)
                (root / "evidence" / "demo-verify" / "verification.json").write_text(json.dumps({"ok": True, "checks": []}))
                g_good = gate.gate6()
                failed_good = [name for _, name, _ in g_good.failed]
                self.assertNotIn("product-first: first live product beat starts by 45s", failed_good)
                self.assertNotIn("demo-recorder verify-demo L1 checks passed", failed_good)
            finally:
                gate.ROOT = orig_root


if __name__ == "__main__":
    unittest.main()
