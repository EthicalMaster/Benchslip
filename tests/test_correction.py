import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))
from records import brief, differences
from suites import case_rows
from tracking import refresh


class CorrectionLoop(unittest.TestCase):
    def test_watch_rechecks_same_case(self):
        with tempfile.TemporaryDirectory() as work:
            root = Path(work, "project")
            tests = root / "tests"
            tests.mkdir(parents=True)
            (tests / "test_math.py").write_text(
                "import unittest\nfrom math_sample import add\n"
                "class Arithmetic(unittest.TestCase):\n"
                "    def test_add(self): self.assertEqual(add(2, 3), 5)\n"
            )
            impl = root / "math_sample.py"
            impl.write_text("def add(a,b): return a-b\n")

            def fixture_suite(files, image, kind):
                proc = subprocess.run(
                    [
                        sys.executable,
                        "-B",
                        "-m",
                        "unittest",
                        "discover",
                        "-s",
                        "tests",
                        "-v",
                    ],
                    cwd=root,
                    capture_output=True,
                )
                return case_rows(kind, proc)

            image = os.getenv("BENCHSLIP_TEST_IMAGE")
            with patch.dict(os.environ, LOCALAPPDATA=work):
                if not image:
                    self.enterContext(patch("suites.suite", side_effect=fixture_suite))

                def audit():
                    return refresh(
                        root, changed_only=True, suite_image=image or "fixture"
                    )

                first = audit()
                self.assertEqual(first["decision"], "blocked")
                self.assertIn("test_math.Arithmetic.test_add", brief(first))
                self.assertEqual(first["test_files"]["python"], ["tests/test_math.py"])
                impl.write_text("def add(a,b): return a+b\n")
                fixed = audit()
                self.assertEqual(fixed["decision"], "eligible")
                self.assertEqual(
                    differences(fixed, first)["tests_now_passing"],
                    ["test_math.Arithmetic.test_add"],
                )
                self.assertIsNone(audit())

    @unittest.skipUnless(shutil.which("node"), "Node unavailable")
    def test_node_case_results(self):
        path = Path(__file__).resolve().parents[1] / "fixtures/plain-js/sum.test.mjs"
        proc = subprocess.run(
            ["node", "--test", "--test-reporter=junit", str(path)], capture_output=True
        )
        self.assertEqual(case_rows("node", proc)[0]["status"], "pass")
