import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))
from integrations import attach_keploy, CoverageError


class ReplayTests(unittest.TestCase):
    def setUp(self):
        self.original = {
            "id": "original",
            "snapshot": "sample",
            "checks": [],
            "decision": "incomplete",
        }

    def test_import_failed_replay_and_strip_raw_output(self):
        xml = b'<testsuites tests="1" failures="1"><testsuite tests="1"><testcase><failure>private request</failure></testcase></testsuite></testsuites>'
        result = attach_keploy(self.original, xml, "sample")
        self.assertEqual(result["decision"], "blocked")
        self.assertEqual(self.original["checks"], [])
        self.assertNotIn("private request", str(result))
        self.assertEqual(len(result["checks"][0]["evidence_sha256"]), 64)

    def test_missing_or_wrong_evidence(self):
        for xml, digest in [(b"invalid", "sample"), (b"<testsuite/>", "old")]:
            with self.assertRaises(CoverageError):
                attach_keploy(self.original, xml, digest)

    def test_empty_suite_incomplete(self):
        result = attach_keploy(self.original, b"<testsuite/>", "sample")
        self.assertEqual(result["decision"], "incomplete")
