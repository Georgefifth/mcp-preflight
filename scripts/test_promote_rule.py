import os
import pathlib
import shutil
import tempfile
import unittest

import code_lint
import promote_rule

PIPELINE_ROOT = pathlib.Path(__file__).resolve().parents[1]

VALID_RULE = """rules:
  - id: no-alert-dialog
    languages: [javascript, typescript]
    severity: WARNING
    message: Use inline status UI instead of blocking window.alert().
    pattern: alert(...)
"""


class PromoteRuleTest(unittest.TestCase):
    def setUp(self):
        if not code_lint.resolve_semgrep_bin():
            self.skipTest("semgrep not installed")
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.tmp_path = pathlib.Path(self.tmp.name)

    def _make_pipeline_copy(self):
        pipe = self.tmp_path / "pipeline"
        shutil.copytree(PIPELINE_ROOT / "rules", pipe / "rules")
        shutil.copytree(PIPELINE_ROOT / "scripts", pipe / "scripts", ignore=shutil.ignore_patterns("node_modules", "__pycache__"))
        return pipe

    def _make_proposal(self, name, rule_txt, bad_txt, good_txt, readme_txt="Learned from trial bug."):
        d = self.tmp_path / "proposals" / name
        d.mkdir(parents=True, exist_ok=True)
        (d / "rule.yaml").write_text(rule_txt, encoding="utf-8")
        (d / "bad.ts").write_text(bad_txt, encoding="utf-8")
        (d / "good.ts").write_text(good_txt, encoding="utf-8")
        (d / "README.md").write_text(readme_txt, encoding="utf-8")
        return d

    def test_verify_and_promote_valid_proposal(self):
        pipe = self._make_pipeline_copy()
        prop = self._make_proposal(
            "no-alert-dialog",
            VALID_RULE,
            'export function warn() { alert("oops"); }\n',
            'export function warn() { return "oops"; }\n',
        )
        ver = promote_rule.verify_proposal(str(prop), pipeline_root=str(pipe))
        self.assertEqual(ver["exit"], 0, ver)
        pro = promote_rule.promote_proposal(str(prop), pipeline_root=str(pipe), severity="error")
        self.assertEqual(pro["exit"], 0, pro)
        promoted_yaml = pipe / "rules" / "code" / "no-alert-dialog.yaml"
        self.assertTrue(promoted_yaml.is_file())
        self.assertIn("severity: ERROR", promoted_yaml.read_text(encoding="utf-8"))
        self.assertTrue((pipe / "rules" / "tests" / "no-alert-dialog" / "bad.ts").is_file())

    def test_rejects_missed_bad_false_positive_good_and_collision(self):
        pipe = self._make_pipeline_copy()
        missed_bad = self._make_proposal(
            "missed-bad",
            VALID_RULE,
            'export const ok = 1;\n',
            'export const clean = 2;\n',
        )
        self.assertEqual(promote_rule.verify_proposal(str(missed_bad), pipeline_root=str(pipe))["exit"], 1)

        false_pos = self._make_proposal(
            "false-pos",
            VALID_RULE,
            'alert("bad");\n',
            'alert("should not fail good");\n',
        )
        self.assertEqual(promote_rule.verify_proposal(str(false_pos), pipeline_root=str(pipe))["exit"], 1)

        collision = self._make_proposal(
            "collision",
            VALID_RULE.replace("no-alert-dialog", "warn-component-timer"),
            'alert("bad");\n',
            'export const clean = 2;\n',
        )
        res_col = promote_rule.verify_proposal(str(collision), pipeline_root=str(pipe))
        self.assertEqual(res_col["exit"], 1)
        self.assertIn("already exists", " ".join(res_col["errors"]))


if __name__ == "__main__":
    unittest.main()
