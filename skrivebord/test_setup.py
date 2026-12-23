"""Check browser choices without starting browsers or changing the system."""
import unittest
from unittest.mock import patch

import gi
gi.require_version("Gtk", "3.0")
import onshape_setup as setup


class SetupTest(unittest.TestCase):
    def test_browser_choices(self):
        with patch.object(setup.Setup, "start"):
            dialog = setup.Setup(None)
        self.addCleanup(dialog.destroy)
        expected = (("Brave", "brave://extensions", "brave-browser"),
                    ("Firefox", "about:debugging#/runtime/this-firefox", "firefox"),
                    ("Chromium", "chrome://extensions", "chromium"))
        for index, (name, address, executable) in enumerate(expected):
            dialog.browser.set_active(index)
            self.assertEqual(dialog.address, address)
            self.assertIn(name, dialog.link.get_label())
            path = setup.EXT / "manifest.json" if name == "Firefox" else setup.EXT
            self.assertTrue(path.exists())
            self.assertEqual(dialog.extension, path)
            with patch.object(setup.shutil, "which", side_effect=lambda cmd: cmd), \
                    patch.object(setup.subprocess, "Popen") as launch:
                dialog.open_browser(dialog.link)
                launch.assert_called_once_with([executable, setup.URL])


if __name__ == "__main__":
    unittest.main()
