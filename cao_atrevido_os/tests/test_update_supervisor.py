import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from caoatrevido_os.update_supervisor import run_update_supervisor
from caoatrevido_os.updater import UpdateError, UpdateInfo


class UpdateSupervisorTests(unittest.TestCase):
    def test_successful_update_is_reported_and_restarts_the_terminal(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            update = UpdateInfo("a" * 40, {"main.py": "b" * 40}, ["main.py"])
            updater = Mock()
            updater.check.return_value = update
            updater.install.return_value = 3
            terminal = Mock(pid=1234)

            with patch(
                "caoatrevido_os.update_supervisor.GitHubUpdater",
                return_value=updater,
            ), patch(
                "caoatrevido_os.update_supervisor._install_requirements",
                return_value="Dependências: requirements.txt instalado.",
            ), patch(
                "caoatrevido_os.update_supervisor._launch_terminal",
                return_value=terminal,
            ) as launch_terminal:
                summary = run_update_supervisor(
                    root,
                    update_pixlet_go=False,
                    restart_terminal=True,
                )

            self.assertIn("atualizado para aaaaaaa (3 ficheiros)", summary)
            self.assertIn("Terminal: será iniciado automaticamente.", summary)
            launch_terminal.assert_called_once_with(root.resolve())
            self.assertEqual(
                (root / "data" / "update-summary.txt").read_text(encoding="utf-8").strip(),
                summary,
            )
            self.assertIn(
                summary,
                (root / "data" / "update-history.log").read_text(encoding="utf-8"),
            )

    def test_update_failure_is_reported_and_terminal_restart_is_still_attempted(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            updater = Mock()
            updater.check.side_effect = UpdateError("GitHub indisponível.")

            with patch(
                "caoatrevido_os.update_supervisor.GitHubUpdater",
                return_value=updater,
            ), patch(
                "caoatrevido_os.update_supervisor._launch_terminal"
            ) as launch_terminal:
                summary = run_update_supervisor(
                    root,
                    update_pixlet_go=False,
                    restart_terminal=True,
                )

            self.assertIn("falha na atualização — GitHub indisponível", summary)
            launch_terminal.assert_called_once_with(root.resolve())


if __name__ == "__main__":
    unittest.main()
