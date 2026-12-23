"""GTK regression tests for movement tuning with isolated settings."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch

import gi
gi.require_version("Gtk", "3.0")
import button_map as bm
import settings_dialog as sd


class SensitivityTest(unittest.TestCase):
    def test_import_and_undo(self):
        with TemporaryDirectory(dir=bm.ROOT / "build") as folder:
            root = Path(folder)
            with patch.multiple(bm, SETTINGS=root / "settings.json", LEGACY=root / "buttons.json"):
                self.exercise(root / "export.json")

    def exercise(self, path):
        data = bm.current()
        data["buttons"][2] = "undo"
        bm.apply(data)
        dialog = sd.SettingsDialog(None)
        dialog.monitor = Mock()
        self.addCleanup(dialog.destroy)
        with patch.object(sd, "choose", return_value=path), patch.object(sd, "confirm", return_value=True):
            dialog.speeds["overall"][0].set_value(75)
            dialog.zone.set_value(12)
            dialog.axes["X"][2].set_active(True)
            dialog.transfer(None, True)
            self.assertEqual(bm.parse_file(path)["speeds"]["overall"], 75)
            dialog.undo.clicked()
            dialog.flush()
            self.assertEqual(bm.current(), data)
            dialog.transfer(None, False)
            self.assertEqual(dialog.speeds["overall"][0].get_value(), 75)
            self.assertTrue(dialog.axes["X"][2].get_active())
            self.assertEqual(bm.read()[2], "undo")
            self.assertFalse(dialog.undo.get_sensitive())


if __name__ == "__main__":
    unittest.main()
