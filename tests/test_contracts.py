import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))
from contracts import verify


class ContractTests(unittest.TestCase):
    def test_duplicate_operation(self):
        files = {
            "openapi.json": json.dumps(
                {
                    "openapi": "3.1.0",
                    "paths": {
                        "/books": {
                            "get": {"operationId": "list"},
                            "post": {"operationId": "list"},
                        }
                    },
                }
            )
        }
        rows = []
        verify(files, lambda *args, **kw: rows.append(args))
        self.assertEqual(rows[0][1], "fail")

    def test_monorepo_lock(self):
        files = {
            "ui/package.json": '{"dependencies":{"a":"2"}}',
            "ui/package-lock.json": '{"lockfileVersion":3,"packages":{"":{"dependencies":{"a":"1"}}}}',
        }
        rows = []
        verify(files, lambda *args, **kw: rows.append(args))
        self.assertEqual(rows[0][1], "fail")
        files["ui/package.json"] = '{"dependencies":{"a":"1"}}'
        verify(files, lambda *args, **kw: rows.append(args))
        self.assertEqual(rows[-1][1], "pass")
