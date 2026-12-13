import copy
import json
import sys
import tempfile
import unittest
from pathlib import Path

from review_stage import run_stage
from smoke_review_models import color_png


class ReviewStageTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.out = self.root / "out"
        self.out.mkdir()
        self.candidates = []
        for name, model, color in (("red-lane", "worker1", (255, 0, 0)), ("blue-lane", "worker2", (0, 0, 255))):
            (self.root / f"{name}.md").write_text("Same fixture and task.")
            (self.root / f"{name}.png").write_bytes(color_png(color) + name.encode())
            self.candidates.append({"id": name, "builder_model": model,
                                    "checks": [[sys.executable, "-c", "pass"]],
                                    "evidence": {"task": f"{name}.md"},
                                    "images": {"desktop": f"{name}.png"}})
        self.config = {"stage": "slice", "requirements": "Task succeeds.", "candidates": self.candidates,
                       "specialists": [{"criteria": "Check task", "models": ["worker1", "worker2"]}],
                       "judges": ["worker1", "judge1", "judge2"], "escalation_judges": ["judge3"],
                       "vision_models": ["worker1", "judge1", "judge2", "judge3"], "fallback": "judge1",
                       "swap_check": True, "require_builder_models": True, "require_agreement": True,
                       "require_failure_reproduction": True}

    def test_anonymous_screenshots_swap_and_escalate(self):
        red = color_png((255, 0, 0))

        def vote(model, prompt, _timeout, _out, images=None):
            if images is None:
                return {"verdict": "PASS", "reason": "The task passed.", "evidence": ["task"]}
            for secret in ("red-lane", "blue-lane", "worker1", "worker2"):
                self.assertNotIn(secret, prompt)
            self.assertEqual(set(images), {"Aimage1", "Bimage1"})
            red_label = next(label[0] for label, data in images.items() if data == red)
            choice = red_label if model != "judge2" else {"A": "B", "B": "A"}[red_label]
            return {"choice": choice, "reason": "The primary action is easier to find.",
                    "evidence": ["Aimage1", "Bimage1"]}

        result = run_stage(self.config, self.root, self.out, call=vote)
        self.assertEqual(result["winner"], "red-lane")
        self.assertEqual([item["model"] for item in result["reviews"]], ["worker2", "worker1"])
        decisions = result["decisions"]
        self.assertEqual([item["model"] for item in decisions], ["judge1", "judge1", "judge2", "judge2", "judge3", "judge3"])
        for index in (0, 2, 4):
            self.assertEqual(decisions[index]["order"], decisions[index + 1]["order"][::-1])

    def test_one_hard_failure_skips_blind_vote(self):
        def verify(model, _prompt, _timeout, _out):
            if model == "worker2":
                return {"verdict": "FAIL", "reason": "The result did not appear after the primary action.",
                        "evidence": ["task"], "failure": {"criterion": "Core task", "expected": "Result shown",
                                                             "observed": "Result missing", "steps": "Click Run"}}
            return {"verdict": "PASS", "reason": "The result appeared.", "evidence": ["task"]}

        result = run_stage(self.config, self.root, self.out, call=verify)
        self.assertEqual((result["winner"], result["basis"], result["decisions"]), ("blue-lane", "acceptance", []))

    def test_unverified_vision_models_cannot_vote(self):
        config = copy.deepcopy(self.config)
        config["vision_models"] = []

        def verify(_model, _prompt, _timeout, _out):
            return {"verdict": "PASS", "reason": "The result appeared.", "evidence": ["task"]}

        result = run_stage(config, self.root, self.out, call=verify)
        self.assertEqual(result["status"], "blocked")
        self.assertEqual(json.loads((self.out / "result.json").read_text())["decisions"], [])

    def test_order_sensitive_votes_do_not_select_a_winner(self):
        def vote(_model, _prompt, _timeout, _out, images=None):
            if images is None:
                return {"verdict": "PASS", "reason": "The task passed.", "evidence": ["task"]}
            return {"choice": "A", "reason": "The first presentation felt clearer.",
                    "evidence": ["Aimage1", "Bimage1"]}

        result = run_stage(self.config, self.root, self.out, call=vote)
        self.assertEqual(result["status"], "blocked")
        self.assertNotIn("winner", result)
        self.assertEqual(len(result["decisions"]), 6)

    def test_single_fallback_is_recorded(self):
        def vote(model, _prompt, _timeout, _out, images=None):
            self.assertEqual(model, "judge1")
            if images is None:
                return {"verdict": "PASS", "reason": "The task passed.", "evidence": ["task"]}
            red = color_png((255, 0, 0))
            choice = "A" if images["Aimage1"] == red else "B"
            return {"choice": choice, "reason": "The primary action is easier to find.",
                    "evidence": ["Aimage1", "Bimage1"]}

        result = run_stage(self.config, self.root, self.out, single=True, call=vote)
        self.assertEqual((result["mode"], result["winner"]), ("single", "red-lane"))
        self.assertEqual(len(result["decisions"]), 2)


if __name__ == "__main__":
    unittest.main()
