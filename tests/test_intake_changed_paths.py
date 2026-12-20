"""Regression tests for bounded trusted intake file routing."""
import unittest
import subprocess
import tempfile
from pathlib import Path
from scripts.intake_changed_paths import generated_only_delta


def encoded(*paths):
    return b"\0".join(p.encode("utf-8") for p in paths) + b"\0"


class IntakeChangedPathTests(unittest.TestCase):
    def test_catalog_only(self):
        self.assertTrue(generated_only_delta(encoded("skills.json")))

    def test_generated_files_from_real_pr_39(self):
        self.assertTrue(generated_only_delta(encoded(
            "README.md", "docs/categories/devtools.md",
            "docs/categories/engineering.md", "docs/categories/productivity.md",
            "docs/categories/research.md", "docs/categories/writing.md",
            "evidence/index/05.json", "evidence/index/3d.json",
            "evidence/index/40.json", "evidence/index/a8.json",
            "evidence/index/fb.json", "evidence/index/routes.json",
            "skills.json")))

    def test_disallow_untrusted_executables_and_renames(self):
        for paths in (
            ("skills.json", ".github/workflows/catalog.yml"),
            ("skills.json", "scripts/intake_pipeline.py"),
            ("skills.json", "docs/categories/../secrets.md"),
            ("skills.json", "evidence/index/zz.json"),
            ("skills.json", "evidence/index/0a.json/extra"),
            ("README.md",),
            ("skills.json", "skills.json"),
            ("skills.json", "evidence/evaluations.json"),
        ):
            with self.subTest(paths=paths):
                self.assertFalse(generated_only_delta(encoded(*paths)))

    def test_branch_behind_main_uses_common_ancestor(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            def git(*args):
                return subprocess.run(
                    ["git", *args], cwd=root, capture_output=True,
                    check=True).stdout
            git("init", "-b", "main")
            git("config", "user.email", "test@example.invalid")
            git("config", "user.name", "Intake test")
            git("config", "gc.auto", "0")
            (root / "skills.json").write_text('{"skills": []}', encoding="utf-8")
            git("add", "skills.json")
            git("commit", "-m", "base")
            git("checkout", "-b", "contribution")
            (root / "skills.json").write_text('{"skills": [1]}', encoding="utf-8")
            (root / "README.md").write_text("generated", encoding="utf-8")
            git("add", "skills.json", "README.md")
            git("commit", "-m", "contributor")
            git("checkout", "main")
            (root / "scripts").mkdir()
            (root / "scripts" / "trusted.py").write_text("pass\n", encoding="utf-8")
            git("add", "scripts/trusted.py")
            git("commit", "-m", "main moved")
            common = git("merge-base", "main", "contribution").decode().strip()
            contribution_delta = git(
                "diff", "--no-renames", "--name-only", "-z",
                common, "contribution")
            main_delta = git(
                "diff", "--no-renames", "--name-only", "-z",
                "main", "contribution")
            self.assertTrue(generated_only_delta(contribution_delta))
            self.assertFalse(generated_only_delta(main_delta))

    def test_malformed_and_bounded(self):
        for raw in (b"", b"skills.json", b"skills.json\0junk",
                    b"skills.json\0\0", b"skills.json\0/abs\0",
                    b"skills.json\0" + b"a"* (256*1024),
                    b"skills.json\0" * 2049):
            with self.subTest(length=len(raw)):
                self.assertFalse(generated_only_delta(raw))


if __name__ == "__main__":
    unittest.main()
