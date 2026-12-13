import json
import os
import pathlib
import sys
import tempfile
import unittest
from unittest.mock import patch

import gate
import precheck


class PrecheckTest(unittest.TestCase):
    def _make_project(self, config, files):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = pathlib.Path(tmp.name)
        (root / "project").mkdir(parents=True, exist_ok=True)
        (root / "project" / "config.json").write_text(json.dumps(config), encoding="utf-8")
        for rel, content in files.items():
            path = root / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(content, encoding="utf-8")
        return root

    def test_passing_project_runs_quality_build_and_test(self):
        py = sys.executable
        root = self._make_project(
            {
                "app_dir": "app",
                "quality_commands": [f'{py} -c "print(\'q-ok\')"'],
                "build": f'{py} -c "print(\'b-ok\')"',
                "test": f'{py} -c "print(\'t-ok\')"',
            },
            {"app/src/main.ts": "export const ok = (a: number) => a + 1;\n"},
        )
        res = precheck.run_precheck(str(root), skip_ui_lint=True)
        self.assertEqual(res["exit"], 0)
        names = [s["name"] for s in res["steps"]]
        self.assertIn("code_lint", names)
        self.assertTrue(any(n.startswith("quality:") for n in names))
        self.assertTrue(any(n.startswith("build:") for n in names))
        self.assertTrue(any(n.startswith("test:") for n in names))

    def test_failing_code_lint_and_failing_build_return_exit_1(self):
        py = sys.executable
        root = self._make_project(
            {
                "app_dir": "app",
                "build": f'{py} -c "import sys; sys.exit(1)"',
            },
            {"app/src/bad.ts": 'export const bad = eval("1+1");\n'},
        )
        res = precheck.run_precheck(str(root), skip_ui_lint=True)
        self.assertEqual(res["exit"], 1)
        statuses = {s["name"]: s["status"] for s in res["steps"]}
        self.assertEqual(statuses["code_lint"], "fail")
        self.assertEqual(statuses[f'build: {py} -c "import sys; sys.exit(1)"'], "fail")

    def test_blocked_semgrep_propagates_exit_2(self):
        root = self._make_project(
            {"app_dir": "."},
            {"src/ok.ts": "export const ok = 1;\n"},
        )
        with patch.dict(os.environ, {"SEMGREP_BIN": ""}):
            res = precheck.run_precheck(str(root), skip_ui_lint=True, require_semgrep=True)
        self.assertEqual(res["exit"], 2)
        self.assertEqual(res["status"], "blocked")

    def test_gate_code_quality_and_visual_review_binding(self):
        root = self._make_project(
            {"app_dir": ".", "review_profile": "vultr"},
            {
                "src/ok.ts": "export const ok = 1;\n",
                "evidence/review/slice-attempt-01/result.json": json.dumps({
                    "status": "passed",
                    "winner": "candidate-1",
                    "reviews": [
                        {"candidate": "candidate-1", "verdict": "PASS", "criteria": "Visual review", "evidence": ["image1"]},
                    ],
                }),
            },
        )
        with patch.object(gate, "ROOT", str(root)), patch.object(gate, "QUICK", True):
            g = gate.Gate(3, "Slice")
            gate.code_quality(g)
            gate.check_slice_visual_review(g)
            self.assertEqual(g.exit_code(), 0, g.failed)

        # Missing passing visual review fails Gate 3 check when slice-attempt exists
        (root / "evidence/review/slice-attempt-01/result.json").write_text(
            json.dumps({"status": "passed", "winner": "candidate-1", "reviews": []}),
            encoding="utf-8",
        )
        with patch.object(gate, "ROOT", str(root)), patch.object(gate, "QUICK", True):
            g2 = gate.Gate(3, "Slice")
            gate.check_slice_visual_review(g2)
            self.assertEqual(g2.exit_code(), 1)


if __name__ == "__main__":
    unittest.main()
