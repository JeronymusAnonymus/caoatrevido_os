import tempfile
import unittest
from pathlib import Path

from caoatrevido_os.games import GAME_CATALOG
from caoatrevido_os.storage import LocalStore
from caoatrevido_os.terminal_ui import CursesTerminal


class CursesNavigationTests(unittest.TestCase):
    def make_terminal(self, root):
        return CursesTerminal(project_root=Path(root))

    def test_arrow_selection_wraps_and_enter_opens_games(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            terminal = self.make_terminal(temporary_directory)

            terminal._move_selection(2)
            self.assertEqual(terminal._items_for_view()[terminal.selected_index][0], "Jogos")
            terminal._activate_selection("admin")
            self.assertEqual(terminal.view, "games")
            self.assertEqual(len(terminal._items_for_view()), len(GAME_CATALOG) + 1)

            terminal._move_selection(-1)
            self.assertEqual(terminal._items_for_view()[terminal.selected_index][0], "Voltar")
            terminal._move_selection(1)
            terminal._activate_selection("admin")
            self.assertEqual(terminal.active_game.slug, "guess")

    def test_load_command_switches_to_game_catalog_or_starts_selected_game(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            store = LocalStore(root / "data" / "caoatrevido.db")
            store.create_account("admin", "correct-horse")
            terminal = CursesTerminal(project_root=root)
            terminal.username = "admin"

            terminal._execute_command("admin", "load")
            self.assertEqual(terminal.view, "games")
            self.assertIsNone(terminal.active_game)

            terminal._execute_command("admin", "load math")
            self.assertEqual(terminal.active_game.slug, "math")
            self.assertEqual(terminal.selected_index, 1)

    def test_arrow_selection_moves_through_shell_history(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            terminal = self.make_terminal(temporary_directory)
            terminal.command_history = ["help", "files"]
            terminal.history_cursor = 2

            self.assertEqual(terminal._move_history(-1), "files")
            self.assertEqual(terminal._move_history(-1), "help")
            self.assertEqual(terminal._move_history(1), "files")
            self.assertEqual(terminal._move_history(1), "")


if __name__ == "__main__":
    unittest.main()