import tempfile
import unittest
from pathlib import Path

from caoatrevido_os.commands import CommandEngine
from caoatrevido_os.storage import LocalStore


class LocalStoreTests(unittest.TestCase):
    def test_account_is_hashed_and_survives_reopen(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            database = Path(temporary_directory) / "memory" / "caoatrevido.db"
            store = LocalStore(database)
            store.create_account("admin", "correct-horse")

            reopened = LocalStore(database)
            self.assertTrue(reopened.verify_account("admin", "correct-horse"))
            self.assertFalse(reopened.verify_account("admin", "wrong-password"))
            with reopened._connect() as connection:
                stored = connection.execute(
                    "SELECT password_hash FROM accounts WHERE username = ?", ("admin",)
                ).fetchone()[0]
            self.assertNotEqual(stored, b"correct-horse")

    def test_history_is_persisted(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            database = Path(temporary_directory) / "caoatrevido.db"
            LocalStore(database).add_history("admin", "help", "Comandos")
            self.assertEqual(LocalStore(database).get_history("admin"), [("help", "Comandos")])


class CommandEngineTests(unittest.TestCase):
    def setUp(self):
        self.engine = CommandEngine()

    def test_winaccess_only_returns_allowlisted_internal_actions(self):
        self.assertEqual(self.engine.execute("winaccess editor").action, "open:editor")
        rejected = self.engine.execute("winaccess cmd_normal=calc")
        self.assertIsNone(rejected.action)
        self.assertIn("Acesso negado", rejected.output)

    def test_browse_requires_http_url(self):
        self.assertIsNone(self.engine.execute("browse file:///etc/passwd").action)
        self.assertEqual(
            self.engine.execute("browse https://example.com").action,
            "browse:https://example.com",
        )

    def test_safe_mode_blocks_operational_commands(self):
        blocked = self.engine.execute("files", safe_mode=True)
        self.assertIn("bloqueado", blocked.output)
        self.assertIsNone(self.engine.execute("SOS", safe_mode=True).action)

    def test_cloud_commands_map_to_auth_and_sync_actions(self):
        self.assertEqual(
            self.engine.execute("cloud.login user@example.com").action,
            "cloud_login:user@example.com",
        )
        self.assertEqual(
            self.engine.execute("cloud.register user@example.com").action,
            "cloud_register:user@example.com",
        )
        self.assertEqual(self.engine.execute("implode true").action, "cloud_backup")
        self.assertEqual(self.engine.execute("cloud.refresh").action, "cloud_restore")


if __name__ == "__main__":
    unittest.main()