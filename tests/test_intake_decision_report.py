import unittest
from scripts.intake_decision_report import decision_report
from scripts.intake_approval import approval_payload


class DecisionReportTests(unittest.TestCase):
    def test_blocked_stages_never_authorize(self):
        for stage in ("boundary", "inspection", "preparation", "offline_validation", "identity_recheck"):
            result = decision_report(stage)
            self.assertEqual(result["status"], "blocked")
            self.assertFalse(result["publication_authorized"])
            self.assertFalse(result["merge_authorized"])
            self.assertFalse(result["offline_validation_passed"])

    def test_completed_report_remains_review_required(self):
        report = {"status": "human_review_required", "base_sha": "a"*40,
                  "head_sha": "b"*40, "reviews": [], "warnings": []}
        files = {"skills.json": "private-marker"}
        bundle = {"report": report, "files": files,
                  "approval_payload": approval_payload(report, files),
                  "decision_digest": "c"*64, "pr": 39, "route": "maintainer"}
        result = decision_report("complete", {"report": report}, bundle)
        self.assertTrue(result["offline_validation_passed"])
        self.assertEqual(result["next_action"], "owner_review")
        self.assertFalse(result["candidate_ci_verified"])
        self.assertFalse(result["merge_authorized"])
        self.assertNotIn("private-marker", str(result))
        with self.assertRaises(ValueError):
            decision_report("complete")
