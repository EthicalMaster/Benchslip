import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

BASE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BASE / "app"))
import engine
import records


class Checks(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="Bench 音 ")
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name) / "project space"
        self.root.mkdir()

    def file(self, name, data):
        path = self.root / name
        path.parent.mkdir(exist_ok=True, parents=True)
        path.write_text(data, encoding="utf-8")
        return path

    def test_good_python_never_imported(self):
        self.file("safe.py", "raise RuntimeError('execution forbidden')")
        self.assertEqual(engine.run(self.root)["decision"], "eligible")
        self.assertEqual(len(list(self.root.iterdir())), 1)

    def test_invalid_source_private_diagnostic(self):
        self.file("bad.py", "def sample_private_value(\n")
        report = engine.run(self.root)
        self.assertEqual(report["decision"], "blocked")
        self.assertEqual(report["checks"][0]["line"], 1)
        self.assertNotIn("sample_private_value", json.dumps(report))

    def test_missing_and_release(self):
        self.file("x.py", "pass")
        for profile in ("standard", "release"):
            self.assertEqual(engine.run(self.root, profile)["decision"], "incomplete")
        self.assertTrue(
            any(
                r["status"] == "manual"
                for r in engine.run(self.root, "release")["checks"]
            )
        )

    def test_unsupported_mixed(self):
        self.file("x.py", "pass")
        self.file("site.tsx", "export default 1")
        self.assertEqual(engine.run(self.root)["decision"], "incomplete")

    def test_empty_and_bad_manifest(self):
        self.assertEqual(engine.run(self.root)["decision"], "incomplete")
        self.file("package.json", "[]")
        self.assertEqual(engine.run(self.root)["decision"], "blocked")

    def test_symlink(self):
        try:
            (self.root / "linked.py").symlink_to(Path(__file__))
        except OSError:
            self.skipTest("Symlink creation unavailable")
        self.assertEqual(engine.run(self.root)["decision"], "incomplete")

    def test_fake_engine(self):
        self.file("x.js", "1")
        fake = self.file("node", "fake")
        fake.chmod(0o700)
        self.assertEqual(engine.run(self.root, node=fake)["decision"], "incomplete")

    def test_source_limits(self):
        self.file("x.py", " " * 1048577)
        self.assertEqual(engine.run(self.root)["decision"], "incomplete")

    def test_cancel(self):
        self.file("hello.py", "pass")
        self.assertEqual(
            engine.run(self.root, cancelled=lambda: True)["decision"], "incomplete"
        )

    def test_private_file_exclusions(self):
        self.file(".env", "synthetic")
        self.file("backups/backup.py", "bad syntax")
        self.file("x.py", "pass")
        self.assertEqual(list(engine.snapshot(self.root)), ["x.py"])

    @unittest.skipUnless(shutil.which("node"), "No installed Node")
    def test_nested_module_types_and_no_execution(self):
        node = shutil.which("node")
        self.file("package.json", '{"type":"module"}')
        self.file("index.js", "export const n = 1; throw Error()")
        self.assertEqual(engine.run(self.root, node=node)["decision"], "eligible")
        self.file("sub/package.json", "{}")
        self.file("sub/index.js", "export const n = 1")
        self.assertEqual(engine.run(self.root, node=node)["decision"], "blocked")
        self.assertEqual(engine.run(self.root)["decision"], "incomplete")

    def test_ruff_contract(self):
        for payload, exitcode, expected in [
            (b"[]", 0, "pass"),
            (b"[]", 1, "error"),
            (b"oops", 0, "error"),
            (b'[{"code":"F401","location":{"row":2},"message":"private"}]', 1, "fail"),
        ]:
            calls = []
            engine.parse_ruff(
                subprocess.CompletedProcess([], exitcode, payload, b""),
                "x.py",
                lambda *args, calls=calls, **kwargs: calls.append(args),
            )
            self.assertEqual(calls[0][1], expected)
            self.assertNotIn("private", str(calls))

    def test_output_cap(self):
        with self.assertRaises(engine.CoverageError):
            engine.execute(
                [sys.executable, "-I", "-S", "-c", "print('x'*1100000)"],
                b"",
                self.temp.name,
            )

    def test_history_export_diff(self):
        with patch.dict(os.environ, LOCALAPPDATA=self.temp.name):
            p = self.file("x.py", "def")
            bad = engine.run(self.root)
            records.save(bad, self.root)
            p.write_text("pass")
            good = engine.run(self.root)
            records.save(good, self.root)
            self.assertNotEqual(good["snapshot"], bad["snapshot"])
            self.assertEqual(
                [r["id"] for r in records.records()], [good["id"], bad["id"]]
            )
            self.assertEqual(
                len(records.differences(good, bad)["no_longer_observed"]), 1
            )
            self.assertEqual(
                records.sarif(bad)["runs"][0]["results"][0]["ruleId"],
                "Python syntax/syntax",
            )
            bad["checks"][0]["path"] = "<unsafe>"
            self.assertIn("&lt;unsafe&gt;", records.html_report(bad))
            self.assertNotIn("<unsafe>", records.html_report(bad))

    def test_no_overlapping_history(self):
        with patch.dict(os.environ, LOCALAPPDATA=str(self.root)):
            with self.assertRaises(ValueError):
                records.save(engine.run(self.root), self.root)
            self.assertFalse((self.root / "Benchslip").exists())


class RuntimeChecks(unittest.TestCase):
    def test_timeout_and_cleanup(self):
        with (
            tempfile.TemporaryDirectory() as work,
            self.assertRaises(subprocess.TimeoutExpired),
        ):
            engine.execute(
                [sys.executable, "-I", "-S", "-c", "import time; time.sleep(20)"],
                b"",
                work,
            )

    def test_malformed_toml_blocks(self):
        with tempfile.TemporaryDirectory() as work:
            root = Path(work)
            (root / "pyproject.toml").write_text("[broken")
            (root / "app.py").write_text("pass")
            self.assertEqual(engine.run(root)["decision"], "blocked")
