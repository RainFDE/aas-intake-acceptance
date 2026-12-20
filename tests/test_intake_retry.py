import unittest
from urllib.error import HTTPError, URLError
from scripts.bounded_requests import BoundedRequests, CollectionPaused


class RetryTests(unittest.TestCase):
    def test_transient_then_success(self):
        calls = []
        def request(path):
            calls.append(path)
            if len(calls) == 1:
                raise URLError("temporary")
            return {"ok": True}
        transport = BoundedRequests(request, retries=2, request_budget=3, sleep=lambda _: None)
        self.assertEqual(transport("/repos/test/repo"), {"ok": True})
        self.assertEqual(transport.requests, 2)
        self.assertEqual(transport.retry_count, 1)

    def test_rate_limit_never_retried(self):
        def request(path):
            raise HTTPError(path, 429, "limit", {}, None)
        transport = BoundedRequests(request, retries=2, sleep=lambda _: self.fail("Unexpected retry"))
        with self.assertRaises(CollectionPaused):
            transport("/repos/test/repo")
        self.assertEqual(transport.requests, 1)

    def test_retry_respects_budget(self):
        def request(path):
            raise TimeoutError()
        transport = BoundedRequests(request, retries=2, request_budget=1, sleep=lambda _: self.fail("Unexpected retry"))
        with self.assertRaises(CollectionPaused):
            transport("/repos/test/repo")
        self.assertEqual(transport.requests, 1)
