import copy
import tempfile
import unittest
from pathlib import Path
from scripts.contributor_intake import plan, read_catalog


class IntakeTests(unittest.TestCase):
    def setUp(self):
        self.base = {"schema_version": "1", "categories": [], "skills": [],
                     "sources": []}
        self.proposed = copy.deepcopy(self.base)
        self.proposed["skills"].append({"id": "owner/repo@sample",
            "source": {"repository": "owner/repo", "verified_on": "2026-12-21"}})
        self.proposed["sources"].append({"repository": "owner/repo"})

    def run_plan(self):
        return plan(self.base, self.proposed, base_sha="a"*40,
                    head_sha="b"*40, observed_on="2026-12-20")

    def test_future_date_requires_observation(self):
        result = self.run_plan()
        self.assertEqual(result["status"], "source_verification_required")
        self.assertEqual(result["warnings"][0]["code"],
                         "verification_date_requires_observation")
        self.assertEqual(result["skill_ids"], ["owner/repo@sample"])
        self.assertEqual(self.proposed["skills"][0]["source"]["verified_on"],
                         "2026-12-21")

    def test_valid_date_not_warned(self):
        self.proposed["skills"][0]["source"]["verified_on"] = "2026-12-20"
        self.assertEqual(self.run_plan()["warnings"], [])

    def test_existing_record_change_rejected(self):
        self.base["skills"] = copy.deepcopy(self.proposed["skills"])
        self.base["skills"][0]["source"]["verified_on"] = "2026-12-19"
        with self.assertRaises(ValueError):
            self.run_plan()

    def test_duplicate_identity_rejected(self):
        self.proposed["skills"] *= 2
        with self.assertRaises(ValueError):
            self.run_plan()

    def test_category_change_rejected(self):
        self.proposed["categories"].append("unexpected")
        with self.assertRaises(ValueError):
            self.run_plan()

    def test_unreferenced_source_rejected(self):
        self.proposed["sources"].append({"repository": "other/repo"})
        with self.assertRaises(ValueError):
            self.run_plan()

    def test_stale_identity_format_rejected(self):
        with self.assertRaises(ValueError):
            plan(self.base, self.proposed, base_sha="main",
                 head_sha="b"*40, observed_on="2026-12-20")

    def test_duplicate_json_key_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "input.json"
            path.write_text('{"skills":[],"skills":[]}', encoding="utf-8")
            with self.assertRaises(ValueError):
                read_catalog(path)

    def test_nonstandard_json_constant_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "input.json"
            path.write_text('{"value":NaN}', encoding="utf-8")
            with self.assertRaises(ValueError):
                read_catalog(path)
