"""Regression tests for publication decisions and immutable inventory."""
import unittest
from scripts.intake_publication import publication_plan
from scripts.intake_inventory import inventory
from scripts.intake_requirements import requirement_signals

A, B, C = "a" * 40, "b" * 40, "c" * 40


class PublicationTests(unittest.TestCase):
    def route(self, **overrides):
        args = dict(pr_number=7, base_sha=A, head_sha=B,
                    current_base_sha=A, current_head_sha=B,
                    fork_repository="example/fork", fork_branch="add-skill",
                    fork_write_authorized=True, owner_approved=True,
                    report={"base_sha": A, "head_sha": B,
                            "status": "human_review_required"})
        args.update(overrides)
        return publication_plan(**args)

    def test_writable(self):
        self.assertEqual(self.route()["expected_sha"], B)
        self.assertFalse(self.route()["merge_authorized"])

    def test_fallback(self):
        result = self.route(fork_write_authorized=False)
        self.assertEqual(result["parent_sha"], B)
        self.assertTrue(result["preserve_original_pr"])
        self.assertFalse(result["send_contributor_message"])

    def test_stale(self):
        self.assertEqual(self.route(current_head_sha=C)["status"], "stale_reinspect")
        self.assertEqual(self.route(current_base_sha=C)["status"], "stale_reinspect")

    def test_unapproved(self):
        self.assertEqual(self.route(owner_approved=False)["status"], "blocked_pending_review")

    def test_wrong_report(self):
        self.assertEqual(self.route(report={"base_sha": C, "head_sha": B})["status"],
                         "report_identity_mismatch")


class InventoryTests(unittest.TestCase):
    def entry(self, **overrides):
        entry = dict(path="SKILL.md", sha=B, type="blob", mode="100644", size=10)
        entry.update(overrides)
        return entry

    def scan(self, entries, **overrides):
        response = dict(sha=A, tree=entries, truncated=False)
        response.update(overrides)
        return inventory("example/repo", A, lambda path: response)

    def test_manifest(self):
        self.assertEqual(self.scan([self.entry()])[0]["blob"], B)

    def test_unsafe_objects(self):
        for entry in (self.entry(mode="120000"), self.entry(path="../secret"),
                      self.entry(path="bad\\path")):
            with self.subTest(entry=entry), self.assertRaises(ValueError):
                self.scan([entry])

    def test_incomplete_tree(self):
        with self.assertRaises(ValueError):
            self.scan([self.entry()], truncated=True)

    def test_duplicate(self):
        with self.assertRaises(ValueError):
            self.scan([self.entry(), self.entry()])

    def test_requirement_signals_do_not_claim_necessity(self):
        report = requirement_signals("Optional API key", source_path="SKILL.md", source_blob=B)
        self.assertEqual(report["signals"][0]["necessity"], "unknown")
        self.assertFalse(report["absence_of_signals_proves_no_requirements"])
