"""Structural smoke checks for the draft. These do not run an API."""

import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class Portal(unittest.TestCase):
    def setUp(self):
        path = ROOT / "docs" / "contracts" / "portal.openapi.json"
        self.paths = json.loads(path.read_text(encoding="utf-8"))["paths"]

    def test_registration_documents_replay(self):
        reg = self.paths["/workers/register"]["post"]
        self.assertIn("409", reg["responses"])
        self.assertTrue(reg["requestBody"]["required"])

    def test_scoped_operations(self):
        for name, method in (("rotate", "post"), ("state", "get")):
            route = self.paths["/workers/{id}/" + name][method]
            self.assertEqual(route["security"], [{"worker": []}])
            self.assertIn("403", route["responses"])
