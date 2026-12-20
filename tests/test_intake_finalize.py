"""Exercise the authorization boundary without external writes."""
import unittest
from scripts.intake_finalize import publish_reviewed
from scripts.intake_approval import approval_payload

A, B, C = "a"*40, "b"*40, "c"*40


class Backend:
    def __init__(self):
        self.identities = (A, B)
        self.writes = []

    def current_pr_identities(self, number):
        return self.identities

    def stage_commit(self, **kwargs):
        return C

    def compare_and_swap(self, **kwargs):
        self.writes.append(kwargs)

    def existing_candidate(self, **kwargs):
        return None

    def create_branch(self, **kwargs):
        self.writes.append(kwargs)


class FinalizeTests(unittest.TestCase):
    def test_authorization_and_stale_report(self):
        report = dict(status="human_review_required", base_sha=A, head_sha=B)
        files = {"skills.json": "{}"}
        approval = approval_payload(report, files)
        backend = Backend()
        def run(login="owner", candidate=files, fork=True):
            def request(path):
                if path == "/user":
                    return {"login": login}
                return {"full_name": "owner/catalog", "owner": {"login": "owner"},
                        "permissions": {"admin": True}}
            return publish_reviewed(report, candidate, approval,
                identity_request=request, repository="owner/catalog", expected_owner="owner",
                pr_number=7, fork_repository="other/catalog", fork_branch="contribution",
                fork_write_authorized=fork, backend=backend)
        self.assertEqual(run(login="other")["status"], "blocked_pending_review")
        self.assertEqual(run(candidate={"skills.json": "[]"})["status"], "blocked_pending_review")
        backend.identities = (A, C)
        self.assertEqual(run()["status"], "stale_reinspect")
        self.assertFalse(backend.writes)
        backend.identities = (A, B)
        self.assertEqual(run()["status"], "candidate_published")
        self.assertEqual(backend.writes[-1]["expected"], B)
        self.assertEqual(run(fork=False)["status"], "candidate_published")
        self.assertEqual(backend.writes[-1]["branch"], "maintainer/intake-7-" + B[:12])
