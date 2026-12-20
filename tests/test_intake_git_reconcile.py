"""Real Git ancestry, contributor path boundary and live main identity tests."""
import json
import subprocess
import tempfile
import unittest
from pathlib import Path

from scripts.intake_git_reconcile import reconcile_git
from scripts.intake_github import live_metadata


class GitReconciliationTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.git("init", "-q", "-b", "main")
        self.git("config", "user.email", "test@example.invalid")
        self.git("config", "user.name", "Intake Test")
        self.catalog = {"sources": [{"repository": "owner/source"}], "skills": [self.skill("old")]}
        self.write_catalog()
        self.ancestor = self.commit()
        self.git("checkout", "-q", "-b", "contributor")
        self.catalog["skills"].append(self.skill("incoming"))
        self.write_catalog()
        self.head = self.commit()
        self.git("checkout", "-q", "main")
        self.catalog["skills"] = [self.skill("old"), self.skill("concurrent")]
        self.catalog["skills"][0]["notes"] = "changed on main"
        self.write_catalog()
        self.main = self.commit()

    def git(self, *args):
        return subprocess.run(["git", *args], cwd=self.root, check=True,
                              capture_output=True, text=True).stdout.strip()

    def skill(self, identity):
        return {"id": identity, "source": {"repository": "owner/source", "verified_on": "2026-12-20"}}

    def write_catalog(self):
        (self.root / "skills.json").write_text(json.dumps(self.catalog), encoding="utf-8")

    def commit(self):
        self.git("add", ".")
        self.git("commit", "-qm", "fixture")
        return self.git("rev-parse", "HEAD")

    def reconcile(self, head=None):
        return reconcile_git(self.root, self.main, head or self.head, "2026-12-20")

    def test_old_base_preserves_current_and_never_checks_out_head(self):
        ancestor, current, candidate = self.reconcile()
        self.assertEqual(ancestor, self.ancestor)
        self.assertEqual(current, self.catalog)
        self.assertEqual(candidate["skills"], current["skills"] + [self.skill("incoming")])
        self.assertEqual(self.git("rev-parse", "HEAD"), self.main)
        self.assertEqual(self.git("status", "--porcelain"), "")

    def test_generated_files_ignored_but_code_rejected(self):
        self.git("checkout", "-q", "contributor")
        (self.root / "README.md").write_text("untrusted", encoding="utf-8")
        head = self.commit()
        self.assertEqual(self.reconcile(head)[0], self.ancestor)
        (self.root / "untrusted.py").write_text("bad", encoding="utf-8")
        with self.assertRaises(ValueError):
            self.reconcile(self.commit())

    def test_duplicate_json_keys_rejected(self):
        self.git("checkout", "-q", "contributor")
        (self.root / "skills.json").write_text('{"skills": [], "skills": [], "sources": []}', encoding="utf-8")
        with self.assertRaises(ValueError):
            self.reconcile(self.commit())


class LiveMetadataTests(unittest.TestCase):
    def test_stale_pr_base_is_not_current_main(self):
        old, current, head = "a"*40, "b"*40, "c"*40
        def request(path):
            if path.endswith("/pulls/39"):
                return {"number": 39, "state": "open",
                        "base": {"sha": old, "ref": "main", "repo": {"full_name": "owner/catalog"}},
                        "head": {"sha": head, "ref": "incoming", "repo": {"full_name": "other/catalog"}}}
            self.assertTrue(path.endswith("/git/ref/heads/main"))
            return {"ref": "refs/heads/main", "object": {"type": "commit", "sha": current}}
        metadata = live_metadata("owner/catalog", 39, request=request)
        self.assertEqual(metadata["base_sha"], current)
        self.assertEqual(metadata["head_sha"], head)
