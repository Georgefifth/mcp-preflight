import copy
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import gate
from benchmark_ux import DIMENSIONS, check_retest, load, remember, review
from review_stage import save
from smoke_review_models import color_png


class BenchmarkUxTest(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.manifest = {"task": "Paste a list and reuse the reviewed result.",
                         "viewport": "64x64", "builder_model": "vultr/glm-5.3-flash", "products": []}
        for index, (name, kind) in enumerate((("ours", "ours"), ("rival", "competitor"))):
            trace = f"{name}-trace.md"
            (self.root / trace).write_text("Opened the UI, pasted the list and inspected the saved result.")
            images = {}
            for state in ("first", "outcome"):
                path = f"{name}-{state}.png"
                (self.root / path).write_bytes(color_png((index, 10, 20)))
                images[state] = path
            self.manifest["products"].append({"id": name, "kind": kind, "access": "observed",
                                              "trace": trace, "screens": images})

    def ratings(self, model, prompt, timeout, out, images):
        self.assertEqual(model, "vultr/mimo-v2.6-flash")
        self.assertIn(self.manifest["task"], prompt)
        self.assertIn("pasted the list", prompt)
        self.assertEqual(list(images), [f"image{i}" for i in range(1, len(images) + 1)])
        return {name: {key: {"score": 3, "observation": "The input and result share a card.", "evidence": label}
                       for key in DIMENSIONS}
                for name, label in (("ours", "image1"), ("rival", "image3")) if label in images}

    def run_review(self, call=None):
        return review(self.manifest, self.root, self.root, call=call or self.ratings)

    def test_same_task_reviews_both_products_and_records_retest(self):
        baseline = self.run_review()
        retest = self.run_review()
        retest["products"]["ours"]["ratings"]["hierarchy"]["score"] = 4
        record = remember(self.root / "history", "travel", baseline, retest,
                          "Moved the result above the input", "The result was visible in the first view.")
        result = load(record)
        self.assertEqual(baseline["status"], "compared")
        self.assertEqual(baseline["products"]["rival"]["captures"]["image3"]["state"], "first")
        self.assertEqual(result["before"]["hierarchy"]["score"], 3)
        self.assertEqual(result["after"]["hierarchy"]["score"], 4)
        self.assertNotIn("captures", result)

    def test_competitor_without_access_has_no_invented_score(self):
        self.manifest["products"][1].update(access="blocked", reason="Public site only has a sign-in screen.")
        result = self.run_review()
        self.assertEqual(result["status"], "limited")
        self.assertNotIn("ratings", result["products"]["rival"])

    def test_cross_product_image_citation_is_rejected(self):
        def wrong_image(*args):
            ratings = self.ratings(*args)
            ratings["ours"]["hierarchy"]["evidence"] = "image3"
            return ratings

        with self.assertRaisesRegex(ValueError, "Invalid score or citation"):
            self.run_review(wrong_image)

    def test_different_task_and_different_competitor_capture_cannot_pass_retest(self):
        baseline = self.run_review()
        retest = copy.deepcopy(baseline)
        retest["task"] = "Rename a list."
        with self.assertRaisesRegex(ValueError, "same task"):
            check_retest(baseline, retest)
        retest = copy.deepcopy(baseline)
        retest["products"]["rival"]["captures"]["image3"]["sha256"] = "different"
        with self.assertRaisesRegex(ValueError, "same competitor captures"):
            check_retest(baseline, retest)

    def test_vultr_slice_gate_requires_both_rounds(self):
        directory = self.root / "evidence" / "ux-benchmark"
        directory.mkdir(parents=True)
        result = self.run_review()
        save(directory / "baseline.json", result)
        check_name = "competitor UX benchmark and retest recorded"
        with patch.multiple(gate, ROOT=str(self.root), config=lambda: {"review_profile": "vultr"},
                            probe_live=lambda _: None, lint=lambda _: None):
            self.assertIn(check_name, [name for _, name, _ in gate.gate3().failed])
            save(directory / "retest.json", result)
            self.assertIn((True, check_name, ""), gate.gate3().checks)


if __name__ == "__main__":
    unittest.main()
