"""Exercise settings without reading or replacing anyone's personal files."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import button_map as bm


class SettingsTest(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory(dir=bm.ROOT / "build")
        self.addCleanup(folder.cleanup)
        root = Path(folder.name)
        paths = patch.multiple(bm, SETTINGS=root / "settings.json", LEGACY=root / "buttons.json")
        paths.start()
        self.addCleanup(paths.stop)
        self.path = root / "transfer.json"

    def test_round_trip(self):
        data = bm.current()
        data["axes"]["X"] = [1.75, 15, "invert"]
        data["buttons"][2] = "keys:Ctrl+Z,Escape"
        bm.apply(data)
        bm.export(self.path)
        stamp = bm.revision()
        bm.save(bm.defaults())
        self.assertNotEqual(stamp, bm.revision())
        self.assertEqual(bm.current()["axes"], data["axes"])
        bm.apply(bm.parse_file(self.path))
        self.assertEqual(bm.current(), data)
        self.assertEqual(bm.SETTINGS.stat().st_mode & 0o777, 0o600)

    def test_speeds(self):
        data = bm.current()
        data["speeds"].update(overall=50, pan=120, zoom=0, rotation=150)
        data["axes"]["X"] = [2, 18, "invert"]
        axes = bm.effective_axes(data)
        self.assertEqual(axes["X"], [1.2, 18, "invert"])
        self.assertEqual([axes[k][0] for k in bm.NAMES[1:]], [0, .6, .75, .75, .75])
        bm.apply(data)
        bm.save(bm.defaults())
        bm.export(self.path)
        self.assertEqual(bm.parse_file(self.path), data)
        data["speeds"].update(overall=300, pan=300)
        self.assertEqual(bm.effective_axes(data)["X"][0], 10)
        data["speeds"]["overall"] = 301
        with self.assertRaises(ValueError):
            bm.apply(data)

    def test_old_export(self):
        data = bm.current()
        old = dict(data, version=1)
        old.pop("speeds")
        self.path.write_text(json.dumps(old))
        self.assertEqual(bm.parse_file(self.path), data)

    def test_legacy(self):
        buttons = bm.defaults()
        buttons[2] = "undo"
        previous = json.dumps(buttons)
        bm.LEGACY.write_text(previous)
        bm.export(self.path)
        self.assertFalse(bm.SETTINGS.exists())
        self.assertEqual(bm.parse_file(self.path)["buttons"], buttons)
        bm.save(bm.defaults())
        self.assertEqual(bm.read(), bm.defaults())
        self.assertEqual(bm.LEGACY.read_text(), previous)

    def test_invalid(self):
        data = bm.current()
        bm.apply(data)
        for change in ({"version": 3}, {"speeds": None}, {"speeds": {}}, {"version": True}, {"buttons": {}},
                       {"buttons": {**data["buttons"], 2: "keys:bad"}},
                       {"axes": {**data["axes"], "Y": [11, 0, "normal"]}},
                       {"axes": {**data["axes"], "X": [1, -1, "invert"]}}):
            self.path.write_text(json.dumps({**data, **change}))
            with self.assertRaises(ValueError):
                bm.parse_file(self.path)
        for raw in (b"\xff", b"{", b'{"a":1,"a":2}', b" " * 65537):
            self.path.write_bytes(raw)
            with self.assertRaises(ValueError):
                bm.parse_file(self.path)
        self.assertEqual(bm.current(), data)

    def test_write_failure(self):
        bm.save(bm.defaults())
        before = bm.SETTINGS.read_bytes()
        with patch.object(bm.os, "replace", side_effect=OSError), self.assertRaises(OSError):
            bm.save(dict.fromkeys(bm.IDS, "undo"))
        for path in (bm.SETTINGS, bm.LEGACY, bm.BASE, self.path.with_suffix(".txt")):
            with self.assertRaises(ValueError):
                bm.export(path)
        self.assertEqual(bm.SETTINGS.read_bytes(), before)


if __name__ == "__main__":
    unittest.main()
