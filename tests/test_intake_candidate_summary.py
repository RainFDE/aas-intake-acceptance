import unittest
from scripts.intake_approval import approval_payload
from scripts.intake_candidate_summary import candidate_summary


class CandidateSummaryTests(unittest.TestCase):
    def bundle(self):
        report = {"status": "human_review_required", "base_sha": "a"*40,
                  "head_sha": "b"*40, "reviews": [], "warnings": []}
        files = {"skills.json": "private-marker"}
        return {"report": report, "files": files,
                "approval_payload": approval_payload(report, files),
                "decision_digest": "c"*64, "pr": 39, "route": "maintainer"}

    def test_safe_summary(self):
        result = candidate_summary(self.bundle())
        self.assertTrue(result["candidate_prepared"])
        self.assertFalse(result["publication_authorized"])
        self.assertFalse(result["candidate_ci_verified"])
        self.assertNotIn("private-marker", str(result))

    def test_changed_candidate_rejected(self):
        bundle = self.bundle()
        bundle["files"]["skills.json"] = "changed"
        with self.assertRaises(ValueError):
            candidate_summary(bundle)

    def test_invalid_route_rejected(self):
        bundle = self.bundle()
        bundle["route"] = "fork"
        with self.assertRaises(ValueError):
            candidate_summary(bundle)

    def test_receipt_rejects_changed_report_or_destination(self):
        from scripts.intake_receipt import verify_receipt
        bundle = self.bundle()
        receipt = candidate_summary(bundle)
        self.assertTrue(verify_receipt(receipt, bundle))
        for key, value in (("pr", 40), ("decision_digest", "d"*64)):
            changed = dict(bundle, **{key: value})
            with self.assertRaises(ValueError):
                verify_receipt(receipt, changed)
        bundle["report"]["warnings"] = ["changed"]
        bundle["approval_payload"] = approval_payload(bundle["report"], bundle["files"])
        with self.assertRaises(ValueError):
            verify_receipt(receipt, bundle)
