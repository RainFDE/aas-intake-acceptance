"""Owner workflow authorization, exact digest binding and create-only publication."""
import json
import unittest
from unittest.mock import patch, Mock
from copy import deepcopy
from scripts.intake_approval import approval_payload
from scripts.intake_bound_approval import bound_approval
from scripts.intake_workflow_publish import (
    REPO, make_handoff, check_transfer, publish_verified, owner_context, reconstruct)


class Backend:
    def __init__(self, base, head):
        self.identities = (base, head)
        self.writes = []
        self.staged = False
    def current_pr_identities(self, number):
        return self.identities
    def stage_commit(self, *, parent, files, base):
        self.staged = True
        return "d"*40
    def existing_candidate(self, **kwargs):
        return None
    def create_branch(self, **kwargs):
        self.writes.append(kwargs)


class WorkflowPublishTests(unittest.TestCase):
    def setUp(self):
        self.base, self.head = "a"*40, "b"*40
        self.metadata = {"base_sha": self.base, "head_sha": self.head,
                         "fork_repository": "other/catalog", "fork_branch": "feature",
                         "maintainer_can_modify": True}
        report = {"base_sha": self.base, "head_sha": self.head, "ancestor_sha": "c"*40,
                  "status": "human_review_required", "observed_on": "2026-12-21"}
        self.files = {"skills.json": "{}"}
        self.approved = bound_approval(report, self.files, REPO, 39, self.metadata, "maintainer")
        self.bundle = {"repository": REPO, "pr": 39, "route": "maintainer",
                       "report": report, "files": self.files, "decision_digest": self.approved,
                       "approval_payload": approval_payload(report, self.files)}
        self.inspection = {"report": report, "revisions": {"schema_version": "1.0.0",
            "records": [{"skill_id": "other/catalog@skill", "commit": "e"*40,
                "manifest_blob": "f"*40, "directory_tree": "1"*40,
                "observed_on": "2026-12-21", "declared_version": None,
                "source": {"repository": "other/catalog", "skill_path": "skill"}}]}}
        self.backend = Backend(self.base, self.head)

    def handoff(self):
        return make_handoff(self.inspection, self.bundle, self.approved, 39, self.metadata)

    def test_owner_only_dispatch_and_rerun(self):
        env = dict(GITHUB_EVENT_NAME="workflow_dispatch", GITHUB_REF="refs/heads/main",
                   GITHUB_REPOSITORY=REPO, GITHUB_ACTOR="MertGedik35",
                   GITHUB_TRIGGERING_ACTOR="MertGedik35")
        self.assertTrue(owner_context(env))
        for k in env:
            self.assertFalse(owner_context(dict(env, **{k: "other"})))

    def test_exact_approval_and_registry_only(self):
        raw = self.handoff()
        transfer = check_transfer(raw, self.approved, 39, self.metadata)
        self.assertEqual(transfer["revisions"], self.inspection["revisions"])
        self.assertNotIn("files", transfer)
        self.assertNotIn("report", transfer)
        self.assertEqual(publish_verified(transfer, self.approved, 39, self.metadata,
                                          self.files, self.backend)["status"], "candidate_published")
        self.assertEqual(self.backend.writes, [{"branch": "maintainer/intake-39-" + self.head[:12],
                                               "commit": "d"*40}])

    def test_bad_digest_or_report_prevents_handoff(self):
        with self.assertRaises(ValueError):
            make_handoff(self.inspection, self.bundle, "0"*64, 39, self.metadata)
        bad = deepcopy(self.inspection)
        bad["report"]["observed_on"] = "2026-12-22"
        with self.assertRaises(ValueError):
            make_handoff(bad, self.bundle, self.approved, 39, self.metadata)

    def test_stale_or_tampered_candidate_no_stage(self):
        raw = self.handoff()
        with self.assertRaises(ValueError):
            check_transfer(raw, self.approved, 39, dict(self.metadata, base_sha="e"*40))
        transfer = check_transfer(raw, self.approved, 39, self.metadata)
        with self.assertRaises(ValueError):
            publish_verified(transfer, self.approved, 39, self.metadata, {"skills.json": "[]"}, self.backend)
        self.backend.identities = ("f"*40, self.head)
        self.assertEqual(publish_verified(transfer, self.approved, 39, self.metadata,
                                          self.files, self.backend)["status"], "stale_reinspect")
        self.assertFalse(self.backend.staged)
        self.assertFalse(self.backend.writes)

    def test_raw_fields_and_oversize_rejected(self):
        bad = deepcopy(self.inspection)
        bad["revisions"]["records"][0]["raw"] = "unreviewed content"
        with self.assertRaises(ValueError):
            make_handoff(bad, self.bundle, self.approved, 39, self.metadata)
        with self.assertRaises(ValueError):
            check_transfer(" "*65537, self.approved, 39, self.metadata)


    def test_reconstruct_uses_exact_base_and_approved_revision_date(self):
        transfer = check_transfer(self.handoff(), self.approved, 39, self.metadata)
        source = {"repository": "other/catalog"}
        current = {"skills": [], "sources": [source]}
        candidate = {"skills": [{"id": "other/catalog@skill",
                                  "source": dict(source, verified_on="2026-12-20")}],
                     "sources": [source]}
        generate = Mock(return_value=self.files)
        with patch("scripts.intake_workflow_publish.reconcile_git",
                   return_value=("c"*40, current, candidate)) as reconcile, patch(
                       "scripts.intake_workflow_publish.subprocess.run",
                       return_value=Mock(stdout=b"{}")) as git:
            self.assertEqual(reconstruct(".", transfer, generate), self.files)
        reconcile.assert_called_once_with(".", self.base, self.head, "2026-12-21")
        self.assertEqual(generate.call_args.args[0]["skills"][0]["source"]["verified_on"],
                         "2026-12-21")
        self.assertEqual(generate.call_args.args[3], transfer["revisions"])
        self.assertEqual(git.call_count, 4)
        self.assertTrue(all(call.args[0][3].startswith(self.base + ":")
                            for call in git.call_args_list))
