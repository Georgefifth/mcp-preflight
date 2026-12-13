import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import gate


class IdeaGateTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        (self.root / "project").mkdir()
        (self.root / "evaluation").mkdir()
        patcher = patch.object(gate, "ROOT", tmp.name)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.write("STATE.md", "- human_approved_idea: no\n")
        self.write("project/config.json", json.dumps({"idea_selection": "evidence-first"}))

    def write(self, path, content):
        (self.root / path).write_text(content)

    def shortlist(self, verdict="supported", first_hand="https://example.org/incident"):
        self.write("project/ideas.md", f"""## Search and rejections
https://example.org/other-approach
## Idea A: A named idea
- User: A club treasurer sending a print order
- Problem: Getting the correct member list takes a second pass
- First-hand evidence: {first_hand}
- Today they: Copy the member list into a second sheet
- Best alternative: Keep the second sheet
- Reason to switch: Review the exact changes before export
- Try-it moment: Open the list and instantly see the missing member
- Core flow: Open, review, export
- Feasibility: One hour
- Rubric fit: Working demo
- Kill criterion: A copied list already catches every omission
## Recommendation
- Decision: shortlist
""")
        self.write("evaluation/idea-cross-check.md", f"## Idea A\n- Verdict: {verdict}\nhttps://example.org/counterexample\n")

    def approve(self, selected):
        self.write("STATE.md", "- human_approved_idea: yes\n")
        self.write("project/brief.md", f"""- Selected idea ID: {selected}
- One-sentence pitch: Review the print list in one pass.
- Primary user: A club treasurer
- Problem: Printing an incomplete list
- Core flow: Open, review, export
- Instant demo path: Load the example list
## Out of scope
- Accounts
- Billing
- Email
""")

    def test_single_supported_idea_can_pass_after_human_choice(self):
        self.shortlist()
        self.assertEqual(gate.gate1().exit_code(), 10)
        self.approve("A")
        self.assertEqual(gate.gate1().exit_code(), 0)
        self.approve("B")
        self.assertEqual(gate.gate1().exit_code(), 1)

    def test_an_unverified_candidate_cannot_be_offered(self):
        self.shortlist(verdict="needs validation")
        self.assertEqual(gate.gate1().exit_code(), 1)
        self.shortlist(first_hand="An unlinked claim")
        self.assertEqual(gate.gate1().exit_code(), 1)

    def test_zero_candidates_waits_with_independent_rejection_evidence(self):
        self.write("project/ideas.md", """## Search and rejections
https://example.org/already-solved
## Recommendation
- Decision: no recommendation
""")
        self.assertEqual(gate.gate1().exit_code(), 1)
        self.write("evaluation/idea-cross-check.md", "## Search and rejections\nhttps://example.org/confirmed\n")
        result = gate.gate1()
        self.assertEqual(result.exit_code(), 10)
        self.assertIn("No idea cleared", result.human[0])
        self.approve("A")
        self.assertEqual(gate.gate1().exit_code(), 1)


if __name__ == "__main__":
    unittest.main()
