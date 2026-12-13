import json
import os
import pathlib
import subprocess
import tempfile
import unittest
from unittest.mock import patch

import code_lint

PIPELINE_ROOT = pathlib.Path(__file__).resolve().parents[1]
RULES_DIR = PIPELINE_ROOT / "rules" / "code"
TESTS_DIR = PIPELINE_ROOT / "rules" / "tests"


class CodeLintTest(unittest.TestCase):
    def _make_project(self, files):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = pathlib.Path(tmp.name)
        for rel, content in files.items():
            path = root / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(content, encoding="utf-8")
        return root

    def test_builtin_semgrep_rules_match_bad_and_allow_good(self):
        if not code_lint.resolve_semgrep_bin():
            self.skipTest("semgrep not installed")
        yaml_files = sorted(RULES_DIR.glob("*.yaml"))
        self.assertGreaterEqual(len(yaml_files), 7)
        for yaml_file in yaml_files:
            with self.subTest(rule_file=yaml_file.name):
                fixture_dir = TESTS_DIR / yaml_file.stem
                self.assertTrue(fixture_dir.is_dir(), f"Missing fixture dir {fixture_dir}")
                bads = sorted(p for p in fixture_dir.iterdir() if p.is_file() and p.name.startswith("bad."))
                goods = sorted(p for p in fixture_dir.iterdir() if p.is_file() and p.name.startswith("good."))
                self.assertTrue(bads, f"No bad.* fixture in {fixture_dir}")
                self.assertTrue(goods, f"No good.* fixture in {fixture_dir}")

                val = subprocess.run(
                    ["semgrep", "--validate", "--config", str(yaml_file), "--metrics=off", "--disable-version-check"],
                    capture_output=True, text=True, check=False,
                )
                self.assertEqual(val.returncode, 0, val.stderr)

                scan = subprocess.run(
                    [
                        "semgrep", "scan", "--config", str(yaml_file),
                        "--metrics=off", "--disable-version-check", "--json", "--quiet",
                        *[str(p) for p in bads + goods],
                    ],
                    capture_output=True, text=True, check=False,
                )
                self.assertIn(scan.returncode, (0, 1), scan.stderr)
                hits = json.loads(scan.stdout).get("results", [])
                hit_names = {pathlib.Path(h["path"]).name for h in hits}
                for b in bads:
                    self.assertIn(b.name, hit_names, f"{yaml_file.name} did not match {b.name}")
                for g in goods:
                    self.assertNotIn(g.name, hit_names, f"{yaml_file.name} falsely matched {g.name}")

    def test_secret_and_todo_core_detection(self):
        fake_key = "sk-" + "aB3dE5fG7hJ9kL1mN3pQ5rS7t"
        root = self._make_project({
            "src/app.ts": f'export const k = "{fake_key}";\n// TODO(core) wire real save\n',
        })
        res = code_lint.lint_project(str(root))
        self.assertEqual(res["exit"], 1)
        rules = {f["rule"] for f in res["fails"]}
        self.assertIn("secret-openai-key", rules)
        self.assertIn("todo-core-marker", rules)

    def test_tracked_env_rejected_but_env_example_allowed(self):
        root = self._make_project({
            ".env": "API_KEY=secret\n",
            ".env.example": "API_KEY=\n",
            "src/index.ts": "export const ok = 1;\n",
        })
        subprocess.run(["git", "-C", str(root), "init", "-q"], check=True)
        subprocess.run(["git", "-C", str(root), "add", ".env.example", "src/index.ts"], check=True)
        res_ok = code_lint.lint_project(str(root))
        self.assertEqual(res_ok["exit"], 0)

        subprocess.run(["git", "-C", str(root), "add", "-f", ".env"], check=True)
        res_bad = code_lint.lint_project(str(root))
        self.assertEqual(res_bad["exit"], 1)
        self.assertIn("tracked-env-file", {f["rule"] for f in res_bad["fails"]})

    def test_suppression_comments_warn_without_global_quota_fail(self):
        root = self._make_project({
            "src/a.ts": "// @ts-ignore ok here\n// eslint-disable-next-line\n// nosemgrep\nexport const x = 1;\n",
        })
        res = code_lint.lint_project(str(root))
        self.assertEqual(res["exit"], 0)
        sup_warns = [w for w in res["warns"] if w["rule"] == "lint-suppression-comment"]
        self.assertEqual(len(sup_warns), 3)

    def test_missing_semgrep_degrades_or_blocks_when_required(self):
        root = self._make_project({
            "src/clean.ts": "export const sum = (a: number, b: number) => a + b;\n",
            "src/bad.ts": 'export const x = eval("1+1");\n',
        })
        with patch.dict(os.environ, {"SEMGREP_BIN": ""}):
            res_fallback = code_lint.lint_project(str(root))
            self.assertEqual(res_fallback["semgrep_status"], "unavailable")
            self.assertEqual(res_fallback["exit"], 1)
            self.assertIn("no-eval-or-dynamic-code-js", {f["rule"] for f in res_fallback["fails"]})

            res_blocked = code_lint.lint_project(str(root), require_semgrep=True)
            self.assertEqual(res_blocked["exit"], 2)
            self.assertEqual(res_blocked["status"], "blocked")

    def test_empty_project_passes_cleanly(self):
        root = self._make_project({"README.md": "hello\n"})
        res = code_lint.lint_project(str(root))
        self.assertEqual(res["exit"], 0)


if __name__ == "__main__":
    unittest.main()
