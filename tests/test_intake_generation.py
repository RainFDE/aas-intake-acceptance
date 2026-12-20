"""Regression tests against the actual checked-in catalog and evidence."""
import copy
import json
import unittest
from pathlib import Path
from scripts.intake_generate import generate_candidate
from scripts.intake_approval import approval_payload, verify_approval

ROOT = Path(__file__).resolve().parents[1]


def load(path):
    return json.loads((ROOT / path).read_text(encoding="utf-8"))


class GenerationTests(unittest.TestCase):
    def test_existing_catalog_roundtrip(self):
        catalog = load("skills.json")
        metrics = load("metrics.json")
        revisions = load("evidence/revisions.json")
        evaluations = load("evidence/evaluations.json")
        requirements = load("evidence/requirements.json")
        args = (catalog, metrics, revisions,
                {"schema_version": revisions["schema_version"], "records": []},
                evaluations, requirements)
        before = copy.deepcopy(args)
        files = generate_candidate(*args)
        self.assertEqual(args, before)
        self.assertEqual(files, generate_candidate(*args))
        self.assertEqual(json.loads(files["skills.json"]), catalog)
        self.assertEqual(json.loads(files["evidence/revisions.json"]), revisions)
        for path, content in files.items():
            self.assertIsInstance(content, str)
            if path != "skills.json" and path != "evidence/revisions.json":
                self.assertEqual(content, (ROOT / path).read_text(encoding="utf-8"), path)

    def test_approval_rejects_changed_content(self):
        report = {"status": "human_review_required", "base_sha": "a"*40,
                  "head_sha": "b"*40}
        files = {"skills.json": "{}"}
        approval = approval_payload(report, files)
        self.assertTrue(verify_approval(approval, report, files))
        self.assertFalse(verify_approval(approval, report, {"skills.json": "[]"}))
        self.assertFalse(verify_approval(approval, dict(report, head_sha="c"*40), files))
