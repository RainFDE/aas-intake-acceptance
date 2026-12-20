"""Exercise real Git object and ref operations using disposable local repositories."""
import subprocess
import tempfile
import unittest
from pathlib import Path
from scripts.intake_git_backend import GitBackend


class GitBackendTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.work = self.root / "work"
        self.remote = self.root / "remote.git"
        self.work.mkdir()
        self.git("init", "-b", "main")
        self.git("config", "user.email", "test@example.invalid")
        self.git("config", "user.name", "Intake test")
        self.git("init", "--bare", str(self.remote))
        self.git("commit", "--allow-empty", "-m", "base")
        self.head = self.git("rev-parse", "HEAD")
        self.git("remote", "add", "origin", str(self.remote))
        self.git("push", "origin", "HEAD:refs/heads/main")
        self.backend = GitBackend(self.work, lambda n: (self.head, self.head),
                                  lambda repo: "origin", "origin")

    def git(self, *args):
        return subprocess.run(["git", *args], cwd=self.work, check=True,
                              capture_output=True, text=True).stdout.strip()

    def test_fast_forward_and_clean_checkout(self):
        commit = self.backend.stage_commit(parent=self.head, files={"skills.json": "{}\n"})
        self.backend.compare_and_swap(repository="example/fork", branch="main",
                                      expected=self.head, commit=commit)
        self.assertEqual(self.git("ls-remote", "origin", "refs/heads/main").split()[0], commit)
        self.assertEqual(self.git("rev-parse", "HEAD"), self.head)
        self.assertEqual(self.git("status", "--porcelain"), "")

    def test_stale_lease(self):
        first = self.backend.stage_commit(parent=self.head, files={"skills.json": "1"})
        second = self.backend.stage_commit(parent=self.head, files={"skills.json": "2"})
        self.backend.compare_and_swap(repository="example/fork", branch="main",
                                      expected=self.head, commit=first)
        with self.assertRaises(subprocess.CalledProcessError):
            self.backend.compare_and_swap(repository="example/fork", branch="main",
                                          expected=self.head, commit=second)

    def test_create_only(self):
        commit = self.backend.stage_commit(parent=self.head, files={"skills.json": "{}"})
        self.backend.create_branch(branch="candidate", commit=commit)
        other = self.backend.stage_commit(parent=self.head, files={"skills.json": "[]"})
        with self.assertRaises(subprocess.CalledProcessError):
            self.backend.create_branch(branch="candidate", commit=other)

    def test_trusted_tree_discards_unreviewed_files_and_modes(self):
        (self.work / "trusted.txt").write_text("trusted", encoding="utf-8")
        self.git("add", "trusted.txt")
        self.git("commit", "-m", "trusted base")
        base = self.git("rev-parse", "HEAD")
        (self.work / "trusted.txt").write_text("unreviewed", encoding="utf-8")
        (self.work / "extra.py").write_text("unreviewed", encoding="utf-8")
        self.git("add", "trusted.txt", "extra.py")
        blob = self.git("hash-object", "-w", "extra.py")
        self.git("update-index", "--add", "--cacheinfo", "120000," + blob + ",skills.json")
        self.git("commit", "-m", "untrusted submission")
        head = self.git("rev-parse", "HEAD")
        commit = self.backend.stage_commit(parent=head, base=base, files={"skills.json": "{}"})
        self.assertEqual(self.git("rev-parse", commit + "^"), head)
        self.assertEqual(self.git("show", commit + ":trusted.txt"), "trusted")
        self.assertEqual(self.git("show", commit + ":skills.json"), "{}")
        self.assertEqual(self.git("ls-tree", commit, "skills.json").split()[0], "100644")
        self.assertEqual(self.git("ls-tree", commit, "extra.py"), "")
        self.assertEqual(self.git("rev-parse", "HEAD"), head)

    def test_existing_candidate_exact_tree_only(self):
        commit = self.backend.stage_commit(parent=self.head, base=self.head, files={"skills.json": "{}"})
        self.backend.create_branch(branch="candidate", commit=commit)
        self.assertEqual(self.backend.existing_candidate(branch="candidate", staged=commit, parent=self.head), commit)
        other = self.backend.stage_commit(parent=self.head, base=self.head, files={"skills.json": "[]"})
        with self.assertRaises(ValueError):
            self.backend.existing_candidate(branch="candidate", staged=other, parent=self.head)
