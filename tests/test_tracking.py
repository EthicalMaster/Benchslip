import io
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from zipfile import ZipFile

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))
from tracking import CoverageError, refresh, unpack, repo_name
from records import records


class TrackingTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name, "src")
        self.root.mkdir()
        self.enterContext(patch.dict(os.environ, LOCALAPPDATA=temp.name))

    def archive(self, path, data):
        stream = io.BytesIO()
        with ZipFile(stream, "w") as out:
            out.writestr(path, data)
        return stream.getvalue()

    def test_local_full_cycle(self):
        p = self.root / "a.py"
        p.write_text("pass")
        self.assertEqual(refresh(self.root)["changes"]["added"], ["a.py"])
        self.assertIsNone(refresh(self.root, changed_only=True))
        p.write_text("if:")
        changed = refresh(self.root, changed_only=True)
        self.assertEqual(changed["decision"], "blocked")
        self.assertEqual(changed["changes"]["modified"], ["a.py"])
        p.unlink()
        self.assertEqual(refresh(self.root)["changes"]["removed"], ["a.py"])
        self.assertEqual(len(records()), 3)

    def test_stylesheet_edit_refreshes_audit(self):
        (self.root / "app.py").write_text("pass")
        css = self.root / "style.css"
        css.write_text("body {}")
        refresh(self.root)
        css.write_text("main {}")
        self.assertEqual(
            refresh(self.root, changed_only=True)["changes"]["modified"], ["style.css"]
        )

    def test_remote_pinned_once(self):
        sha = b'{"sha":"' + b"a" * 40 + b'"}'
        with patch(
            "tracking.fetch", side_effect=[sha, self.archive("root/a.py", "pass"), sha]
        ) as fetch:
            url = "https://github.com/example/repo"
            self.assertEqual(refresh(url)["decision"], "eligible")
            self.assertIn("a" * 40, fetch.call_args.args[0])
            self.assertIsNone(refresh(url, changed_only=True))

    def test_invalid_sources(self):
        for value in [
            "http://github.com/a/b",
            "https://github.com.evil/a/b",
            "https://github.com/a/..",
        ]:
            with self.assertRaises(CoverageError):
                repo_name(value)
        with self.assertRaises(CoverageError):
            unpack(self.archive("root/../x.py", "pass"))
