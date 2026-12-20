import unittest
from copy import deepcopy
from scripts.intake_rebase import reconcile_catalog


def skill(identity, repository="owner/source"):
    return {"id": identity, "source": {"repository": repository, "verified_on": "2026-12-20"}}


class RebaseTests(unittest.TestCase):
    def setUp(self):
        self.ancestor = {"skills": [skill("old")], "sources": [{"repository": "owner/source"}]}
        self.submitted = deepcopy(self.ancestor)
        self.submitted["skills"].append(skill("incoming"))
        self.current = deepcopy(self.ancestor)
        self.current["skills"][0]["notes"] = "updated on main"
        self.current["skills"].append(skill("concurrent"))

    def run_rebase(self):
        return reconcile_catalog(self.ancestor, self.submitted, self.current,
                                 ancestor_sha="a"*40, current_sha="b"*40,
                                 head_sha="c"*40, observed_on="2026-12-20")

    def test_preserves_current_records_and_inputs(self):
        before = deepcopy(self.current)
        candidate = self.run_rebase()
        self.assertEqual(candidate["skills"], before["skills"] + [skill("incoming")])
        self.assertEqual(self.current, before)

    def test_duplicate_skill_blocked(self):
        self.current["skills"].append(skill("incoming"))
        with self.assertRaises(ValueError):
            self.run_rebase()

    def test_submitted_edit_blocked(self):
        self.submitted["skills"][0]["notes"] = "unapproved edit"
        with self.assertRaises(ValueError):
            self.run_rebase()

    def test_changed_referenced_source_blocked(self):
        self.current["sources"][0]["notes"] = "changed"
        with self.assertRaises(ValueError):
            self.run_rebase()

    def test_identical_concurrent_source_reused(self):
        source = {"repository": "owner/new"}
        self.submitted["sources"].append(source)
        self.submitted["skills"][-1] = skill("incoming", "owner/new")
        self.current["sources"].append(deepcopy(source))
        self.assertEqual(self.run_rebase()["sources"], self.current["sources"])

    def test_conflicting_concurrent_source_blocked(self):
        self.submitted["sources"].append({"repository": "owner/new"})
        self.submitted["skills"][-1] = skill("incoming", "owner/new")
        self.current["sources"].append({"repository": "owner/new", "notes": "different"})
        with self.assertRaises(ValueError):
            self.run_rebase()
