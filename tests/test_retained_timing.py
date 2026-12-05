import unittest

from ai_brief.research_audit import _retained_timing_subtotal
from ai_brief.source_identity import source_identity
from ai_brief.storage import BriefError


class RetainedTimingTests(unittest.TestCase):
    def setUp(self):
        url = "https://example.com/source"
        self.cancellation = {"status": "not_dispatched", "elapsed_seconds": None, "reserved_seconds": 30,
                             "operation_id": "source", "not_dispatched_evidence_sha256": "a" * 64}
        self.record = {"url": url, "elapsed_seconds": 19.721028,
                       "attempt_records": [self.cancellation, {"status": "ok", "elapsed_seconds": 19.721028}]}
        self.op = {"kind": "source", "input_hash": source_identity(url)["hash"], "elapsed_seconds": None,
                   "reserved_seconds": 30, "result_archive": "b" * 64, "result_file": "a" * 64}
        self.records = {"source": (self.op, "c" * 64)}
        self.authenticated = {"source"}

    def validate(self):
        return _retained_timing_subtotal(self.record, self.records, self.authenticated)

    def test_preserves_no_dispatch_reservation_and_result(self):
        self.assertEqual(self.validate(), [{"operation_id": "source", "reserved_seconds": 30,
                                           "archive_sha256": "b" * 64, "result_sha256": "a" * 64,
                                           "status_sha256": "c" * 64}])
        self.assertIsNone(self.cancellation["elapsed_seconds"])

    def test_missing_proof_or_unknown_dispatch_refused(self):
        self.authenticated.clear()
        with self.assertRaisesRegex(BriefError, "authenticated zero dispatch"):
            self.validate()
        self.authenticated.add("source")
        self.cancellation["status"] = "unknown"
        with self.assertRaisesRegex(BriefError, "authenticated zero dispatch"):
            self.validate()

    def test_missing_reservation_or_wrong_result_refused(self):
        self.op["reserved_seconds"] = 0
        with self.assertRaisesRegex(BriefError, "full reservation"):
            self.validate()
        self.op["reserved_seconds"] = 30
        self.op["result_file"] = "d" * 64
        with self.assertRaisesRegex(BriefError, "original source result"):
            self.validate()

    def test_even_small_subtotal_discrepancy_refused(self):
        self.record["elapsed_seconds"] += 0.00000001
        with self.assertRaisesRegex(BriefError, "exactly match"):
            self.validate()

    def test_ordered_float_sum_does_not_change_retained_reservation(self):
        self.record["attempt_records"] = [self.cancellation, {"status": "failed", "elapsed_seconds": 0.1},
                                          {"status": "failed", "elapsed_seconds": 0.2},
                                          {"status": "ok", "elapsed_seconds": 0.3}]
        for original in (0.6, 0.6000000000000001):
            self.record["elapsed_seconds"] = original
            self.assertEqual(self.validate()[0]["reserved_seconds"], 30)
            self.assertEqual(self.record["elapsed_seconds"], original)
