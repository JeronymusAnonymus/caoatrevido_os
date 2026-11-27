import tempfile
import unittest
from pathlib import Path

from caoatrevido_os.cli import TerminalApp
from caoatrevido_os.storage import LocalStore


class TerminalAppTests(unittest.TestCase):
    def test_first_run_creates_local_account_and_accepts_commands(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            store = LocalStore(root / "data" / "caoatrevido.db")
            inputs = iter(["admin", "help", "off"])
            passwords = iter(["correct-horse", "correct-horse"])
            output = []
            app = TerminalApp(
                project_root=root,
                store=store,
                input_fn=lambda prompt: next(inputs),
                password_fn=lambda prompt: next(passwords),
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

            def no_input(prompt):
                raise EOFError

            app = TerminalApp(
                project_root=root,
                input_fn=no_input,
                password_fn=no_input,
                output_fn=output.append,
            )
            app.run()

            self.assertIn("Sessão encerrada.", output)


if __name__ == "__main__":
    unittest.main()