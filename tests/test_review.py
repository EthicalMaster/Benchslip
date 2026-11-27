import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))
from engine import CoverageError, run
from review import junit, receipt, reviewed


class EvidenceTests(unittest.TestCase):
    def test_junit_outcomes(self):
        for body, status in [
            ("<testcase/>", "pass"),
            ("<testcase><failure/></testcase>", "fail"),
            ("<testcase><skipped/></testcase>", "skip"),
            ("", "skip"),
        ]:
            self.assertEqual(
                junit(("<testsuite>" + body + "</testsuite>").encode())[0], status
            )

    def test_inconsistent_and_dtd(self):
        for xml in (
            b'<testsuite tests="2"><testcase/></testsuite>',
            b"<!DOCTYPE x><testsuite/>",
            b"<testsuite><error/></testsuite>",
        ):
            with self.assertRaises(CoverageError):
                junit(xml)

    def test_receipt_validation(self):
        for data in (b"{}", b"pass", b"[]"):
            self.assertEqual(receipt(data, "security", "sha")[0], "error")

    def test_review_never_overrides_coverage_or_mutates_original(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d, "src")
            root.mkdir()
            p = root / "example.py"
            p.write_text("pass")
            original = run(root, profile="release")
            evidence = Path(d, "results.xml")
            evidence.write_text("<testsuite><testcase/></testsuite>")
            receipts = []
            for label in (
                "Dependency and secrets review",
                "Build and deployment rehearsal",
            ):
                path = Path(d, str(len(receipts)) + ".json")
                path.write_text(
                    json.dumps(
                        {
                            "category": label,
                            "snapshot": original["snapshot"],
                            "basis": "Fixture check",
                            "outcome": "pass",
                        }
                    )
                )
                receipts.append(path)
            derived = reviewed(original, root, evidence, *receipts)
            self.assertEqual(derived["decision"], "incomplete")
            self.assertEqual(derived["parent"], original["id"])
            self.assertEqual(original["checks"][-1]["status"], "manual")
            p.write_text("raise ValueError")
            with self.assertRaises(CoverageError):
                reviewed(original, root, evidence, *receipts)
