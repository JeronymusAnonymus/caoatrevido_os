import tempfile
import unittest
from pathlib import Path

from caoatrevido_os.cli import TerminalApp
from caoatrevido_os.storage import LocalStore


class FakeFirebaseClient:
    is_authenticated = True
    email = "cloud@example.com"

    def __init__(self):
        self.uploaded_snapshot = None
        self.snapshot_to_download = None
        self.logged_out = False

    def upload_snapshot(self, snapshot):
        self.uploaded_snapshot = snapshot

    def download_snapshot(self):
        return self.snapshot_to_download

    def logout(self):
        self.logged_out = True


class TerminalAppTests(unittest.TestCase):
    def test_first_run_creates_local_account_and_accepts_commands(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            store = LocalStore(root / "data" / "caoatrevido.db")
            inputs = iter(["admin", "help", "off"])
            passwords = iter(["correct-horse", "correct-horse"])
            output = []

            def next_input(prompt):
                del prompt
                return next(inputs)

            def next_password(prompt):
                del prompt
                return next(passwords)

            app = TerminalApp(
                project_root=root,
                store=store,
                input_fn=next_input,
                password_fn=next_password,
                output_fn=output.append,
            )

            app.run()

            self.assertTrue(store.verify_account("admin", "correct-horse"))
            self.assertTrue(any(item.startswith("Comandos:") for item in output))
            self.assertEqual(
                [command for command, _ in store.get_history("admin")],
                ["help", "off"],
            )

    def test_eof_exits_without_requiring_a_tty(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            output = []

            def no_input(_prompt):
                del _prompt
                raise EOFError

            app = TerminalApp(
                project_root=root,
                input_fn=no_input,
                password_fn=no_input,
                output_fn=output.append,
            )
            app.run()

            self.assertIn("Sessão encerrada.", output)

    def test_cloud_snapshot_contains_note_and_history_but_not_local_account_data(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            store = LocalStore(root / "data" / "caoatrevido.db")
            store.create_account("admin", "correct-horse")
            store.add_history("admin", "help", "Comandos")
            (root / "data" / "workspace").mkdir(parents=True)
            (root / "data" / "workspace" / "nota.txt").write_text(
                "nota cloud", encoding="utf-8"
            )
            firebase = FakeFirebaseClient()
            app = TerminalApp(project_root=root, store=store, firebase_client=firebase)

            app._cloud_backup("admin")

            self.assertEqual(firebase.uploaded_snapshot["note"], "nota cloud")
            self.assertEqual(
                firebase.uploaded_snapshot["history"],
                [{"command": "help", "output": "Comandos"}],
            )
            self.assertNotIn("password", str(firebase.uploaded_snapshot).lower())
            self.assertNotIn("salt", str(firebase.uploaded_snapshot).lower())

    def test_cloud_restore_replaces_note_and_local_history(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            store = LocalStore(root / "data" / "caoatrevido.db")
            store.create_account("admin", "correct-horse")
            store.add_history("admin", "old", "old output")
            firebase = FakeFirebaseClient()
            firebase.snapshot_to_download = {
                "version": 1,
                "note": "restored note",
                "history": [{"command": "help", "output": "remote output"}],
            }
            app = TerminalApp(project_root=root, store=store, firebase_client=firebase)

            app._cloud_restore("admin")

            self.assertEqual(
                (root / "data" / "workspace" / "nota.txt").read_text(encoding="utf-8"),
                "restored note",
            )
            self.assertEqual(
                store.get_history("admin"), [("help", "remote output")]
            )


if __name__ == "__main__":
    unittest.main()