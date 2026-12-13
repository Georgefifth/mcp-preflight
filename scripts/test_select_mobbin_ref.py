import json
import pathlib
import tempfile
import unittest

import review_stage
import select_mobbin_ref
import visual_refine


class SelectMobbinRefTest(unittest.TestCase):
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

    def _cands(self, root):
        p1 = visual_refine.PNG_SIG + b"cand-one"
        p2 = visual_refine.PNG_SIG + b"cand-two"
        p3 = visual_refine.PNG_SIG + b"cand-three"
        for name, data in (("cand-1.png", p1), ("cand-2.png", p2), ("cand-3.png", p3)):
            p = root / "design/references" / name
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(data)
        return [
            root / "design/references/cand-1.png",
            root / "design/references/cand-2.png",
            root / "design/references/cand-3.png",
        ], (p1, p2, p3)

    def _vote(self, winner, borrowed=None):
        return {
            "per_candidate": {
                "ref1": {"usable_strengths": ["Clean sticky rail"], "weaknesses_for_this_task": ["Dense header"]},
                "ref2": {"usable_strengths": ["Crisp hairline list"], "weaknesses_for_this_task": ["No left summary"]},
                "ref3": {"usable_strengths": ["Clear empty state"], "weaknesses_for_this_task": ["Too wide"]},
            },
            "primary_winner": winner,
            "reason": f"{winner} fits the core workflow best.",
            "optional_borrowed_detail": borrowed,
        }

    def test_consensus_locks_primary_without_tiebreaker(self):
        root = self._make_project({"project/brief.md": "# Brief\nChecklist app."})
        refs, (p1, p2, _p3) = self._cands(root)
        called = []

        def fake_call(model, _prompt, _timeout, _out, _images=None):
            called.append(model)
            return self._vote("ref1", {"from": "ref2", "detail": "Hairline divider spacing"})

        res = select_mobbin_ref.select_reference(
            root=root,
            refs=refs,
            judges=["vultr/mimo-v2.6-pro", "vultr/qwen3.8-flash-next"],
            tiebreaker="vultr/glm-5.3",
            call=fake_call,
        )
        self.assertEqual(res["exit"], 0, res)
        self.assertEqual(res["winner"], "ref1")
        self.assertEqual(res["basis"], "consensus")
        self.assertEqual(called, ["vultr/mimo-v2.6-pro", "vultr/qwen3.8-flash-next"])
        self.assertEqual((root / "design/references/mobbin-primary.png").read_bytes(), p1)
        self.assertEqual((root / "design/references/mobbin-secondary.png").read_bytes(), p2)
        sel_md = (root / "design/references/mobbin-selection.md").read_text(encoding="utf-8")
        self.assertIn("Anti-Frankenstein Guardrail", sel_md)
        self.assertIn("Hairline divider spacing", sel_md)
        self.assertTrue((root / "evidence/mobbin-selection/result.json").is_file())

    def test_disagreement_invokes_tiebreaker(self):
        root = self._make_project({})
        refs, (_p1, p2, _p3) = self._cands(root)
        replies = {
            "vultr/mimo-v2.6-pro": self._vote("ref1"),
            "vultr/qwen3.8-flash-next": self._vote("ref2"),
            "vultr/glm-5.3": self._vote("ref2"),
        }
        called = []

        def fake_call(model, *_args):
            called.append(model)
            return replies[model]

        res = select_mobbin_ref.select_reference(
            root=root,
            refs=refs,
            judges=["vultr/mimo-v2.6-pro", "vultr/qwen3.8-flash-next"],
            tiebreaker="vultr/glm-5.3",
            call=fake_call,
        )
        self.assertEqual(res["exit"], 0)
        self.assertEqual(res["winner"], "ref2")
        self.assertEqual(res["basis"], "tiebreaker")
        self.assertEqual(called, ["vultr/mimo-v2.6-pro", "vultr/qwen3.8-flash-next", "vultr/glm-5.3"])
        self.assertEqual((root / "design/references/mobbin-primary.png").read_bytes(), p2)

    def test_three_way_split_falls_back_to_primary_judge(self):
        root = self._make_project({})
        refs, _ = self._cands(root)
        replies = {
            "vultr/mimo-v2.6-pro": self._vote("ref3"),
            "vultr/qwen3.8-flash-next": self._vote("ref1"),
            "vultr/glm-5.3": self._vote("ref2"),
        }
        res = select_mobbin_ref.select_reference(
            root=root,
            refs=refs,
            judges=["vultr/mimo-v2.6-pro", "vultr/qwen3.8-flash-next"],
            tiebreaker="vultr/glm-5.3",
            call=lambda m, *_a: replies[m],
        )
        self.assertEqual(res["exit"], 0)
        self.assertEqual(res["winner"], "ref3")
        self.assertEqual(res["basis"], "primary_fallback")
        self.assertEqual(len(res["votes"]), 3)

    def test_rejects_too_few_refs_and_corrupt_image(self):
        root = self._make_project({"bad.png": b"not-an-image", "ok.png": visual_refine.PNG_SIG + b"ok"})
        r1 = select_mobbin_ref.select_reference(root=root, refs=[root / "ok.png"])
        self.assertEqual(r1["exit"], 2)
        r2 = select_mobbin_ref.select_reference(root=root, refs=[root / "ok.png", root / "bad.png"])
        self.assertEqual(r2["exit"], 2)

    def test_falls_back_on_quota_exhausted(self):
        root = self._make_project({
            "project/config.json": json.dumps({"fallback_vision_model": "respan/gpt-5.4"}),
        })
        refs, _ = self._cands(root)
        called = []

        def fake_call(model, *_args):
            called.append(model)
            if model.startswith("vultr/"):
                raise review_stage.ModelUnavailable("quota exhausted")
            return self._vote("ref2")

        res = select_mobbin_ref.select_reference(
            root=root,
            refs=refs,
            judges=["vultr/mimo-v2.6-pro", "vultr/qwen3.8-flash-next"],
            call=fake_call,
        )
        self.assertEqual(res["exit"], 0)
        self.assertEqual(res["winner"], "ref2")
        self.assertTrue(all(v["model"] == "respan/gpt-5.4" for v in res["votes"]))
        self.assertEqual(called.count("respan/gpt-5.4"), 2)


if __name__ == "__main__":
    unittest.main()
