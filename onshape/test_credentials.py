"""Test TLS lifecycle in memory without touching the user's keyring."""
import unittest
from unittest.mock import patch

import bridge
import gi
gi.require_version("Secret", "1")
from gi.repository import Secret


class CredentialsTest(unittest.TestCase):
    def test_first_start_and_reuse(self):
        with patch.object(Secret, "password_lookup_sync", return_value=None) as lookup, \
                patch.object(Secret, "password_store_sync", return_value=True) as store:
            pem, mode = bridge.credentials()
            self.assertEqual(mode, "keyring")
            self.assertTrue(store.call_args.args[4] == pem)
            lookup.return_value = pem
            again, mode = bridge.credentials()
            self.assertTrue(again == pem and mode == "keyring")
            store.assert_called_once()

    def test_invalid_and_fallback(self):
        with patch.object(Secret, "password_lookup_sync", return_value="invalid"), \
                patch.object(Secret, "password_store_sync", return_value=False):
            pem, mode = bridge.credentials()
            self.assertEqual(mode, "session")
            self.assertTrue(bridge.reusable(pem))

    def test_different_address(self):
        with patch.object(bridge, "HOST", "127.0.0.1"):
            pem = bridge.new_credentials()
        self.assertFalse(bridge.reusable(pem))


if __name__ == "__main__":
    unittest.main()
