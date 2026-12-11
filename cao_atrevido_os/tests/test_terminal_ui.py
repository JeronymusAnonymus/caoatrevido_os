import tempfile
import unittest
from pathlib import Path

from caoatrevido_os.games import GAME_CATALOG
from caoatrevido_os.storage import LocalStore
from caoatrevido_os.terminal_ui import CursesTerminal
from caoatrevido_os.tk_terminal import TkTerminal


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

    def test_clear_command_clears_the_curses_terminal_buffer(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            terminal = self.make_terminal(temporary_directory)
            terminal.output_lines = [("old output", "output")]

            terminal.backend.perform_action(
                terminal.backend.engine.execute("clear"), "admin"
            )

            self.assertEqual(terminal.output_lines, [])


class TkTerminalExitTests(unittest.TestCase):
    def test_alt_f4_is_ignored_and_window_close_has_no_confirmation(self):
        terminal = TkTerminal.__new__(TkTerminal)

        self.assertEqual(terminal._on_alt_f4(None), "break")
        self.assertIsNone(terminal._ignore_window_close())

    def test_backend_shutdown_closes_the_window(self):
        class FakeRoot:
            destroyed = False

            def destroy(self):
                self.destroyed = True

        class FakeBackend:
            current_user_id = "firebase-uid"

        terminal = TkTerminal.__new__(TkTerminal)
        terminal.root = FakeRoot()
        terminal.backend = FakeBackend()
        terminal.closing = False
        terminal.prompt_active = True
        terminal.backend_done = False

        terminal._backend_finished()

        self.assertTrue(terminal.root.destroyed)
        self.assertTrue(terminal.backend_done)


if __name__ == "__main__":
    unittest.main()