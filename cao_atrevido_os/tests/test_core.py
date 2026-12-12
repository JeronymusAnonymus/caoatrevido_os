import tempfile
import unittest
import random
from pathlib import Path

from caoatrevido_os.commands import CommandEngine
from caoatrevido_os.games import (
    PPT_BEATS,
    PPT_CHOICES,
    ppt_computer_choice,
    ppt_result,
    start_game,
    submit_game_answer,
)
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

    def test_winaccess_runs_windows_commands_and_keeps_internal_shortcuts(self):
        self.assertEqual(self.engine.execute("winaccess editor").action, "open:editor")
        result = self.engine.execute(r'winaccess dir "C:\Program Files"')
        self.assertEqual(
            result.action, r'windows_command:dir "C:\Program Files"'
        )
        blocked = self.engine.execute("winaccess dir", safe_mode=True)
        self.assertIsNone(blocked.action)
        self.assertIn("bloqueado", blocked.output)

    def test_browse_requires_http_url(self):
        self.assertIsNone(self.engine.execute("browse file:///etc/passwd").action)
        self.assertEqual(
            self.engine.execute("browse https://example.com").action,
            "browse:https://example.com",
        )

    def test_appstore_commands_list_install_and_respect_safety_mode(self):
        self.assertEqual(
            self.engine.execute("appstore list").action,
            "appstore:list",
        )
        self.assertEqual(
            self.engine.execute("appstore installed").action,
            "appstore:installed",
        )
        self.assertEqual(
            self.engine.execute("appstore install calculator").action,
            "appstore:install:calculator",
        )
        self.assertEqual(
            self.engine.execute("appstore install community_app").action,
            "appstore:install:community_app",
        )
        self.assertIsNone(self.engine.execute("appstore install ../bad").action)
        blocked = self.engine.execute("appstore list", safe_mode=True)
        self.assertIsNone(blocked.action)
        self.assertIn("bloqueado", blocked.output)

    def test_command_help_history_and_clear_are_available_case_insensitively(self):
        help_result = self.engine.execute("HELP history")
        self.assertIn("history", help_result.output)
        self.assertEqual(
            self.engine.execute("PAIXEL olá").action,
            "paixel:olá",
        )
        self.assertEqual(
            self.engine.execute("PAIXEL").action,
            "paixel:",
        )
        self.assertEqual(self.engine.execute("history").action, "history:20")
        self.assertEqual(self.engine.execute("history 100").action, "history:100")
        self.assertIsNone(self.engine.execute("history 101").action)
        self.assertEqual(self.engine.execute("CLS").action, "clear_terminal")
        self.assertEqual(self.engine.execute("pixlet-go update").action, "pixlet_go:update")
        self.assertEqual(
            self.engine.execute('search "two words"').action,
            "search:two words",
        )
        self.assertIn("Quiseste dizer help", self.engine.execute("hep").output)

    def test_safe_mode_blocks_operational_commands(self):
        blocked = self.engine.execute("files", safe_mode=True)
        self.assertIn("bloqueado", blocked.output)
        self.assertIsNone(self.engine.execute("SOS", safe_mode=True).action)
        self.assertIsNone(self.engine.execute("pixlet-go", safe_mode=True).action)
        self.assertIn(
            "bloqueado",
            self.engine.execute("USCinfo", safe_mode=True).output,
        )

    def test_update_check_is_blocked_in_safe_mode(self):
        result = self.engine.execute("update_check")
        self.assertEqual(result.action, "update_check")
        blocked = self.engine.execute("update_check", safe_mode=True)
        self.assertIsNone(blocked.action)
        self.assertIn("bloqueado", blocked.output)

    def test_uscinfo_routes_public_status_topics_and_exposes_mode_status(self):
        self.assertEqual(self.engine.execute("USCinfo").action, "uscinfo:todos")
        self.assertEqual(
            self.engine.execute("USCinfo jogadores").action,
            "uscinfo:jogadores",
        )
        self.assertIsNone(self.engine.execute("USCinfo credenciais").action)
        self.assertIn("desativado", self.engine.execute("osaccess").output)
        self.assertIn("ativo", self.engine.execute("osaccess", safe_mode=True).output)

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

    def test_load_opens_catalog_and_only_accepts_registered_games(self):
        self.assertEqual(self.engine.execute("load").action, "game_menu")
        self.assertEqual(self.engine.execute("load GUESS").action, "load_game:guess")
        unknown = self.engine.execute("load ../../some_file.py")
        self.assertIsNone(unknown.action)
        self.assertIn("Jogo desconhecido", unknown.output)

    def test_start_os_is_unknown_now(self):
        # The `start os` command was removed: the desktop opens
        # automatically after login in window mode. In the terminal it is
        # an unknown command that points the user at help.
        result = self.engine.execute("start os")
        self.assertIsNone(result.action)
        self.assertIn("Comando desconhecido", result.output)
        self.assertIn("help", result.output)
        invalid = self.engine.execute("start cmd")
        self.assertIsNone(invalid.action)
        self.assertIn("Comando desconhecido", invalid.output)
        self.assertNotIn("start os", self.engine.execute("help").output)

    def test_wiki_lists_error_ids_and_shows_resolution(self):
        index = self.engine.execute("wiki").output
        self.assertIn("CAO26x00007", index)
        self.assertIn("wiki <ID>", index)

        page = self.engine.execute("wiki cao26x00007").output
        self.assertIn("firebase_config.json", page)
        self.assertIn("Como resolver:", page)

        missing = self.engine.execute("wiki CAO26x99999").output
        self.assertIn("CAO26x00008", missing)
        self.assertIn("history", self.engine.execute("wiki terminal").output)
        self.assertIn("Pixlet-Go", self.engine.execute("wiki pixlet-go").output)

    def test_wiki_is_available_in_safety_mode_and_listed_in_help(self):
        self.assertIn("wiki", self.engine.execute("help").output)
        self.assertIn("Wiki", self.engine.execute("wiki", safe_mode=True).output)


class BuiltInGameTests(unittest.TestCase):
    def test_guess_game_gives_direction_and_finishes_on_correct_answer(self):
        state = start_game("guess", random.Random(7))
        hint, finished = submit_game_answer(state, str(state.target - 1))
        self.assertEqual(hint, "É mais alto.")
        self.assertFalse(finished)
        result, finished = submit_game_answer(state, str(state.target))
        self.assertIn("tentativas", result)
        self.assertTrue(finished)

    def test_math_game_tracks_score(self):
        rng = random.Random(11)
        state = start_game("math", rng)
        result, finished = submit_game_answer(state, str(state.left + state.right), rng)
        self.assertIn("Pontuação: 1", result)
        self.assertFalse(finished)
        self.assertEqual(state.score, 1)

    def test_ppt_result_covers_all_nine_throws(self):
        for player in PPT_CHOICES:
            for computer in PPT_CHOICES:
                result = ppt_result(player, computer)
                if player == computer:
                    self.assertEqual(result, "draw", (player, computer))
                elif PPT_BEATS[player] == computer:
                    self.assertEqual(result, "win", (player, computer))
                else:
                    self.assertEqual(result, "lose", (player, computer))

    def test_ppt_computer_choice_is_a_valid_throw(self):
        rng = random.Random(3)
        for _ in range(20):
            self.assertIn(ppt_computer_choice(rng), PPT_CHOICES)


if __name__ == "__main__":
    unittest.main()