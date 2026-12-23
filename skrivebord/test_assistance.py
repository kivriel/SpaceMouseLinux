"""Exercise first-run progress and connection messages without changing user settings."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import gi
gi.require_version("Gtk", "3.0")
gi.require_version("GdkPixbuf", "2.0")
import assistance as help_ui


class HelpTests(unittest.TestCase):
    def test_progress(self):
        with TemporaryDirectory(dir=help_ui.bm.ROOT / "build") as folder:
            path = Path(folder) / "setup-progress.json"
            with patch.multiple(help_ui, INSTALLED=True, PROGRESS=path):
                self.assertEqual(help_ui.progress(), 0)
                for step in range(help_ui.DONE + 1):
                    help_ui.remember(step)
                    self.assertEqual(help_ui.progress(), step)
                path.write_text('{"step": -1}')
                self.assertEqual(help_ui.progress(), 0)
                path.write_text('invalid')
                self.assertEqual(help_ui.progress(), 0)

    def test_connection_messages(self):
        for device, clients, frames, expected in [
                (False, 0, 0, "Plug in"), (True, 0, 0, "Ctrl+F5"),
                (True, 1, 0, "move the cap"), (True, 1, 23, "23")]:
            state = dict(device=device, clients=clients, frames=frames)
            self.assertIn(expected, help_ui.check_message(state))

    def test_fingerprint_mismatch(self):
        with patch.object(help_ui.setup, "session_id", return_value="test"), \
                patch.object(help_ui.setup, "fingerprint", return_value="00" * 32), \
                patch.object(help_ui.ssl, "get_server_certificate", return_value="test"), \
                patch.object(help_ui.ssl, "PEM_cert_to_DER_cert", return_value=b"test"), \
                patch.object(help_ui.http.client, "HTTPSConnection") as connect:
            with self.assertRaisesRegex(ValueError, "mismatch"):
                help_ui.status()
            connect.assert_not_called()


if __name__ == "__main__":
    unittest.main()
