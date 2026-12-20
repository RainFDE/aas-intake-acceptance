import unittest
from scripts.intake_bound_approval import bound_approval


class BoundApprovalTests(unittest.TestCase):
    def test_context_binding(self):
        report = {"status": "human_review_required", "base_sha": "a"*40, "head_sha": "b"*40}
        metadata = {"base_sha": "a"*40, "head_sha": "b"*40,
                    "fork_repository": "other/catalog", "fork_branch": "feature",
                    "maintainer_can_modify": True}
        files = {"skills.json": "{}"}
        def decision(number=1, repo="owner/catalog", route="fork", meta=metadata):
            return bound_approval(report, files, repo, number, meta, route)
        original = decision()
        self.assertNotEqual(original, decision(number=2))
        self.assertNotEqual(original, decision(repo="owner/another"))
        self.assertNotEqual(original, decision(route="maintainer"))
        self.assertNotEqual(original, decision(meta=dict(metadata, fork_branch="another")))
        self.assertNotEqual(original, decision(meta=dict(metadata, fork_repository="another/catalog")))
        with self.assertRaises(ValueError):
            decision(meta=dict(metadata, head_sha="c"*40))
        with self.assertRaises(ValueError):
            decision(meta=dict(metadata, maintainer_can_modify=False))
