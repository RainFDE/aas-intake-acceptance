"""Test publication without contacting GitHub."""
import unittest
from scripts.intake_publish import publish_candidate

A, B, C = "a"*40, "b"*40, "c"*40


class Backend:
    def __init__(self):
        self.identities = (A, B)
        self.writes = []
        self.stale_after_stage = False
        self.existing = None

    def current_pr_identities(self, number):
        return self.identities

    def stage_commit(self, *, parent, files, base):
        if base != A or parent != B:
            raise AssertionError("Incorrect trusted tree binding")
        if self.stale_after_stage:
            self.identities = (A, C)
        return C

    def compare_and_swap(self, **kwargs):
        self.writes.append(kwargs)

    def existing_candidate(self, **kwargs):
        return self.existing

    def create_branch(self, **kwargs):
        self.writes.append(kwargs)


class PublishTests(unittest.TestCase):
    def route(self, status="fork_candidate"):
        return dict(status=status, pr_number=7, base_sha=A, head_sha=B,
                    repository="example/fork", branch="candidate")

    def test_fork_expected_head(self):
        backend = Backend()
        result = publish_candidate(self.route(), {"skills.json": "{}"}, backend)
        self.assertEqual(result["commit"], C)
        self.assertEqual(backend.writes[0]["expected"], B)
        self.assertFalse(result["merge_authorized"])

    def test_fallback_create_only(self):
        backend = Backend()
        publish_candidate(self.route("maintainer_candidate"), {"skills.json": "{}"}, backend)
        self.assertEqual(backend.writes, [{"branch": "candidate", "commit": C}])

    def test_stale_after_stage(self):
        backend = Backend()
        backend.stale_after_stage = True
        self.assertEqual(publish_candidate(self.route(), {"skills.json": "{}"}, backend)["status"],
                         "stale_reinspect")
        self.assertFalse(backend.writes)

    def test_unapproved(self):
        with self.assertRaises(ValueError):
            publish_candidate(self.route("blocked_pending_review"), {"skills.json": "{}"}, Backend())

    def test_unexpected_files(self):
        for path in (".github/workflows/test.yml", "docs/categories/../bad", "evidence/index/../../bad", "docs/categories/extra.py", "evidence/index/extra.json"):
            with self.subTest(path=path), self.assertRaises(ValueError):
                publish_candidate(self.route(), {"skills.json": "{}", path: "bad"}, Backend())

    def test_retry_reuses_existing_candidate(self):
        backend = Backend()
        backend.existing = C
        result = publish_candidate(self.route("maintainer_candidate"), {"skills.json": "{}"}, backend)
        self.assertTrue(result["reused"])
        self.assertFalse(backend.writes)
