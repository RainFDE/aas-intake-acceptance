import unittest
from scripts.intake_reconcile import reconcile


class ReconcileTests(unittest.TestCase):
    def test_fallback_lifecycle(self):
        head, candidate = "a"*40, "b"*40
        original = {"number": 39, "state": "open", "head": {"sha": head}}
        alternative = {"number": 41, "state": "open", "merged_at": None,
                       "head": {"sha": candidate, "ref": "maintainer/intake-39-" + head[:12],
                                "repo": {"full_name": "owner/catalog"}}}
        def run(alternatives=(), source=original):
            return reconcile(source, alternatives, repository="owner/catalog",
                             number=39, approved_head=head, candidate_commit=candidate)
        self.assertEqual(run()["status"], "manual_creation_required")
        self.assertFalse(run()["close_original"])
        self.assertEqual(run([alternative])["status"], "reuse_existing")
        self.assertEqual(run([alternative, alternative])["status"], "blocked_duplicate")
        self.assertEqual(run([dict(alternative, merged_at="2026-12-21")])["status"], "blocked_duplicate")
        self.assertEqual(run([dict(alternative, state="closed")])["status"], "blocked_existing_alternative")
        self.assertEqual(run(source=dict(original, state="closed"))["status"], "blocked_original_not_open")
        self.assertEqual(run(source=dict(original, head={"sha": "c"*40}))["status"], "stale_reinspect")

        older = dict(alternative, head=dict(alternative["head"], ref="maintainer/intake-39-" + "c"*12))
        self.assertEqual(run([older])["status"], "blocked_duplicate")
        self.assertEqual(run([dict(older, state="closed", merged_at="2026-12-20")])["status"], "blocked_duplicate")
        self.assertEqual(run([dict(older, state="closed")])["status"], "manual_creation_required")

        deleted = dict(alternative, head=dict(alternative["head"], repo=None))
        self.assertEqual(run([deleted])["status"], "manual_creation_required")
        self.assertEqual(run([deleted, alternative])["status"], "reuse_existing")
