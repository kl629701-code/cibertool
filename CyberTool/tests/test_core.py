import tempfile
import unittest
from pathlib import Path

from database.db import Database
from modules.base import load_modules


class CoreTest(unittest.TestCase):
    def test_all_actions_in_simulation(self):
        mods = load_modules()
        self.assertEqual(len(mods), 9)
        for m in mods:
            for a in m.actions():
                self.assertTrue(a.func("", True).lines, f"{m.name}: {a.label}")

    def test_export_import(self):
        with tempfile.TemporaryDirectory() as d:
            a, b = Database(Path(d, "a.db")), Database(Path(d, "b.db"))
            a.add("nfc", "x", {"uid": 1})
            a.export_json(Path(d, "e.json"))
            b.import_json(Path(d, "e.json"))
            self.assertEqual(b.items()[0]["data"], {"uid": 1})
