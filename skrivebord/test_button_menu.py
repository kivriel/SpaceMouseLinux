"""Run with /usr/bin/python3 under a GTK desktop session."""
import unittest
from unittest.mock import patch
import gi
gi.require_version("Gtk", "3.0")
from gi.repository import Gtk
import button_map as bm
from button_dialog import ButtonDialog, GROUPS, HELP


class MenuTest(unittest.TestCase):
    def setUp(self):
        self.window = Gtk.Window()
        with patch.object(bm, "read", return_value=bm.defaults()):
            self.dialog = ButtonDialog(self.window)
        self.addCleanup(self.window.destroy)
        self.addCleanup(self.dialog.destroy)

    def test_assignment(self):
        initial = self.dialog.mapping()
        self.assertEqual(initial, bm.defaults())
        self.assertEqual(len(self.dialog.rows), 15)
        menu = self.dialog.rows[2][1]
        self.assertEqual(set(menu.items), set(bm.ACTIONS))
        for key, (item, _) in menu.items.items():
            for _ in range(2):
                item.activate()
                self.assertEqual(self.dialog.mapping(), {**initial, 2: key})
                self.assertEqual(menu.caption.get_text(), bm.ACTIONS[key])
                self.assertEqual(menu.get_tooltip_text(), HELP[key])
                self.assertEqual(item.get_tooltip_text(), HELP[key])
                self.assertEqual([k for k, (it, _) in menu.items.items() if it.get_active()], [key])
                for title, parent in menu.groups.items():
                    self.assertEqual(parent.get_label().startswith("✓"), key in GROUPS[title])
        self.dialog.reset()
        self.assertEqual(self.dialog.mapping(), initial)

    def test_all_rows(self):
        for i, (tag, menu) in self.dialog.rows.items():
            self.dialog.highlight(1 << (i-1))
            self.assertIn("▶", tag.get_text())
            menu.items["fit"][0].activate()
        self.assertEqual(self.dialog.mapping(), dict.fromkeys(bm.IDS, "fit"))


if __name__ == "__main__":
    unittest.main()
