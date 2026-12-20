import unittest
from scripts.intake_identity import authenticate_owner
from scripts.intake_summary import public_summary


class IdentityTests(unittest.TestCase):
    def test_owner_and_nonowner(self):
        repo = {"full_name": "Owner/catalog", "owner": {"login": "Owner"},
                "permissions": {"admin": True}}
        for login, expected in (("owner", True), ("other", False)):
            self.assertEqual(authenticate_owner(
                lambda path: {"login": login} if path == "/user" else repo,
                "Owner/catalog", "Owner"), expected)
        repo["permissions"]["admin"] = False
        self.assertFalse(authenticate_owner(
            lambda path: {"login": "Owner"} if path == "/user" else repo,
            "Owner/catalog", "Owner"))

    def test_summary_does_not_disclose_raw_data(self):
        result = public_summary({"report": {"status": "human_review_required",
            "base_sha": "a"*40, "head_sha": "b"*40,
            "reviews": [{"path": "PRIVATE_MARKER"}], "warnings": ["PRIVATE_MARKER"]},
            "candidate": "PRIVATE_MARKER"})
        self.assertNotIn("PRIVATE_MARKER", str(result))
        self.assertFalse(result["publication_authorized"])
