import tempfile
import unittest
from pathlib import Path
from scripts.intake_materialize import materialize
from scripts.intake_approval import approval_payload


class MaterializeTests(unittest.TestCase):
    def bundle(self, extra=None):
        report = {"status": "human_review_required", "base_sha": "a"*40,
                  "head_sha": "b"*40, "reviews": []}
        files = {"skills.json": "catalog", "README.md": "readme",
                 "evidence/revisions.json": "revisions"}
        files.update(extra or {})
        return {"report": report, "files": files,
                "approval_payload": approval_payload(report, files),
                "decision_digest": "c"*64, "pr": 39, "route": "maintainer"}

    def test_only_generated_files_written(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "evidence").mkdir()
            materialize(self.bundle(), root)
            self.assertEqual((root / "skills.json").read_bytes(), b"catalog")

    def test_untrusted_paths_rejected_before_write(self):
        for path in ("scripts/catalog.py", "../escape", "evidence/index/zz.json"):
            with tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                (root / "evidence").mkdir()
                with self.assertRaises(ValueError):
                    materialize(self.bundle({path: "unsafe"}), root)
                self.assertFalse((root / "skills.json").exists())
