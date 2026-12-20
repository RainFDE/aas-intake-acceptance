import unittest
from scripts.benchmark_intake import benchmark


class IntakeBenchmarkTests(unittest.TestCase):
    def test_hundred_submissions(self):
        result = benchmark(100, 16)
        self.assertEqual(result["review_required"], 90)
        self.assertEqual(result["blocked"], 10)
        self.assertLessEqual(result["synthetic_requests"], 2000)
        self.assertFalse(result["live_github_verified"])
