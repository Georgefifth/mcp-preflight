import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import gate


VALUE_CASE = """- Current workflow: Copy the previous trip's list and remove unused items in a spreadsheet.
- Representative case: Compare a person's two authorized trip lists using one carried-over item.
- Required capabilities: Paste and edit that person's list, then reuse the reviewed list.
- Observable payoff: Start the next trip with the reviewed items already present.
- Next use or one-off payoff: Open the next trip and add its first new item.
"""


class SliceValueGateTest(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        patcher = patch.object(gate, "ROOT", directory.name)
        patcher.start()
        self.addCleanup(patcher.stop)
        for path in gate.SLICE_REVIEW_INPUTS:
            self.write(path, "Slice input\n")
        self.write("project/spec.md", f"## Product value\n{VALUE_CASE}")
        self.write("contracts/slice.md", "- [ ] Given a personal list, when I paste it, then it is editable.\n")

    def write(self, path, content):
        path = self.root / path
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content)

    def write_review(self, product_value="PASS", findings=VALUE_CASE):
        self.write("evaluation/contract-review-slice.md", f"""- contract: contract-review-slice
- verdict: PASS
- product value: {product_value}
- reviewed slice digest: {gate.slice_review_digest()}

## Product value findings
{findings}
- Contract coverage: Personal-list paste and follow-on trip checks.
""")

    def value_gate(self):
        result = gate.Gate(2, "Spec")
        gate.check_slice_contract_review(result)
        return result

    def test_legacy_contract_pass_does_not_approve_product_value(self):
        self.write("evaluation/contract-review-slice.md", "- contract: contract-review-slice\n- verdict: PASS\n")
        self.assertEqual(self.value_gate().exit_code(), 1)

    def test_demo_only_rejection_blocks_despite_otherwise_passing_review(self):
        self.write("contracts/slice.md", "- [ ] Given the Lisbon example, when I cut three rows, then 15 remain.\n")
        for verdict in ("FAIL", "BLOCKED"):
            with self.subTest(verdict=verdict):
                self.write_review(product_value=verdict)
                self.assertEqual(self.value_gate().exit_code(), 1)

    def test_current_review_passes_and_contract_edit_requires_review(self):
        self.write_review()
        self.assertEqual(self.value_gate().exit_code(), 0)
        contract = self.root / "contracts/slice.md"
        text = contract.read_text()
        contract.write_text(text.replace("[ ]", "[x]"))
        self.assertEqual(self.value_gate().exit_code(), 0)
        contract.write_text(text.replace("a personal list", "the bundled example"))
        self.assertIn("slice review matches the current brief and contract",
                      [name for _, name, _ in self.value_gate().failed])

    def test_review_with_missing_follow_on_or_one_off_assessment_fails(self):
        self.write_review(findings=VALUE_CASE.split("- Next use")[0])
        self.assertEqual(self.value_gate().exit_code(), 1)

    def test_slice_requires_observed_product_use_even_with_passing_evaluation(self):
        self.write_review()
        for outcome in ("", "BLOCKED", "PASS"):
            with self.subTest(outcome=outcome):
                self.write("evaluation/slice-round-1.md", f"- contract: slice\n- verdict: PASS\n- product use: {outcome}\n")
                with patch.multiple(gate, probe_live=lambda _: None, lint=lambda _: None,
                                    eval_passes=lambda *_: None):
                    checks = {name: ok for ok, name, _ in gate.gate3().checks}
                self.assertEqual(checks["independent evaluation verified the product-use task"], outcome == "PASS")


if __name__ == "__main__":
    unittest.main()
