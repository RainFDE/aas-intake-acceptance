"""Synthetic immutable GitHub source, independent of real contributor PRs."""
import base64
import copy
import hashlib
import unittest
from unittest.mock import patch
from scripts.intake_pipeline import inspect_contribution
from scripts.intake_finalize import prepare_candidate
from pathlib import Path
import json


def load(path):
    return json.loads((Path(__file__).resolve().parents[1] / path).read_text(encoding="utf-8"))


def blob(raw):
    return hashlib.sha1(("blob %d\0" % len(raw)).encode() + raw).hexdigest()


class PipelineTests(unittest.TestCase):
    def test_new_skill_and_missing_license(self):
        manifest = b"---\nname: sample\ndescription: Sample skill\n---\nUse local text.\n"
        license_text = b"MIT License\n"
        m, l = blob(manifest), blob(license_text)
        commit, root, subtree = "c"*40, "d"*40, "e"*40
        prefix = "/repos/example/sample/git/"
        def entry(path, sha, kind, mode, size=0):
            return dict(path=path, sha=sha, type=kind, mode=mode, size=size)
        root_entries = [entry("sample", subtree, "tree", "040000"),
                        entry("LICENSE", l, "blob", "100644", len(license_text))]
        responses = {
            prefix+"commits/"+commit: dict(sha=commit, tree=dict(sha=root)),
            prefix+"trees/"+root: dict(sha=root, tree=root_entries, truncated=False),
            prefix+"trees/"+subtree: dict(sha=subtree, truncated=False,
                tree=[entry("SKILL.md", m, "blob", "100644", len(manifest))]),
        }
        for sha, raw in ((m, manifest), (l, license_text)):
            responses[prefix+"blobs/"+sha] = dict(sha=sha, size=len(raw),
                encoding="base64", content=base64.b64encode(raw).decode())
        base = dict(schema_version="1.0.0", skills=[], sources=[], categories=[], description="Test")
        proposed = copy.deepcopy(base)
        proposed["sources"].append(dict(repository="example/sample"))
        proposed["skills"].append(dict(id="example/sample@sample", source=dict(
            repository="example/sample", skill_path="sample", ref="main",
            verified_commit_sha=commit, verified_blob_sha=m, verified_on="2099-01-01")))
        def run():
            return inspect_contribution(base, proposed, base_sha="a"*40, head_sha="b"*40,
                observed_on="2026-01-01", request=lambda path: responses[path])
        report, candidate, evidence = run()
        self.assertEqual(report["status"], "human_review_required", report)
        self.assertEqual(candidate["skills"][0]["source"]["verified_on"], "2026-01-01")
        self.assertEqual(proposed["skills"][0]["source"]["verified_on"], "2099-01-01")
        self.assertEqual(evidence["records"][0]["directory_tree"], subtree)
        self.assertFalse(report["publication_authorized"])
        self.assertEqual(report["inventory_bytes"], len(manifest))
        self.assertEqual(report["inventory_entries"], 1)
        with patch("scripts.intake_pipeline.MAX_INTAKE_REVIEW_BYTES", len(manifest)-1):
            self.assertEqual(run()[0]["status"], "blocked")
        with patch("scripts.intake_pipeline.MAX_INTAKE_ENTRIES", 0):
            self.assertEqual(run()[0]["status"], "blocked")
        # Run the same immutable fixture against the actual catalog and registries.
        real_base = load("skills.json")
        real_proposed = copy.deepcopy(real_base)
        skill = copy.deepcopy(real_base["skills"][0])
        skill.update(id="example/sample@sample", name="sample",
                     description="Sample local text skill", license="MIT",
                     publisher_type="community", compatibility="Local text", notes="Synthetic test")
        skill["source"] = dict(proposed["skills"][0]["source"],
            repository_url="https://github.com/example/sample",
            skill_url="https://github.com/example/sample/blob/main/sample/SKILL.md")
        real_proposed["skills"].append(skill)
        real_proposed["sources"].append(dict(repository="example/sample",
            repository_license="MIT", license_url="https://github.com/example/sample/blob/main/LICENSE"))
        real_report, real_candidate, real_evidence = inspect_contribution(
            real_base, real_proposed, base_sha="a"*40, head_sha="b"*40,
            observed_on="2026-12-20", request=lambda path: responses[path])
        self.assertEqual(real_report["status"], "human_review_required")
        args = (real_report, real_candidate, load("metrics.json"),
                load("evidence/revisions.json"), real_evidence,
                load("evidence/evaluations.json"), load("evidence/requirements.json"))
        files, approval = prepare_candidate(*args)
        self.assertEqual((files, approval), prepare_candidate(*args))
        self.assertEqual(len(json.loads(files["skills.json"])["skills"]), len(real_base["skills"])+1)
        previous = args[3]["records"]
        self.assertEqual(json.loads(files["evidence/revisions.json"])["records"][:len(previous)], previous)
        # Publish the generated candidate only to a disposable local Git remote.
        import subprocess
        import tempfile
        from scripts.intake_git_backend import GitBackend
        from scripts.intake_publish import publish_candidate
        with tempfile.TemporaryDirectory() as directory:
            work = Path(directory) / "work"
            work.mkdir()
            def git(*args):
                return subprocess.run(["git", *args], cwd=work, check=True,
                                      capture_output=True, text=True).stdout.strip()
            git("init", "-b", "main")
            git("config", "user.email", "test@example.invalid")
            git("config", "user.name", "Intake test")
            git("commit", "--allow-empty", "-m", "base")
            base_sha = git("rev-parse", "HEAD")
            git("commit", "--allow-empty", "-m", "submission")
            head_sha = git("rev-parse", "HEAD")
            remote = str(Path(directory) / "remote.git")
            git("init", "--bare", remote)
            # Disable background maintenance in disposable repositories so cleanup
            # cannot race with receive-pack auto-gc.
            for repo in (str(work), remote):
                git("-C", repo, "config", "gc.auto", "0")
                git("-C", repo, "config", "maintenance.auto", "false")
            git("push", remote, "HEAD:refs/heads/contribution")
            backend = GitBackend(work, lambda n: (base_sha, head_sha),
                                 lambda repo: remote, remote)
            route = dict(status="fork_candidate", base_sha=base_sha,
                         head_sha=head_sha, pr_number=7, repository="example/fork",
                         branch="contribution")
            result = publish_candidate(route, files, backend)
            self.assertEqual(result["status"], "candidate_published")
            self.assertEqual(git("show", result["commit"] + ":skills.json"),
                             files["skills.json"].strip())
            fallback = dict(route, status="maintainer_candidate", branch="candidate")
            self.assertEqual(publish_candidate(fallback, files, backend)["status"],
                             "candidate_published")
            self.assertEqual(git("rev-parse", "HEAD"), head_sha)
            self.assertEqual(git("status", "--porcelain"), "")
        root_entries.pop()
        self.assertEqual(run()[0]["status"], "blocked")
