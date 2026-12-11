import tempfile
import unittest
import subprocess
from pathlib import Path
from types import SimpleNamespace
from typing import Any, Dict, List, Optional, Tuple
from unittest.mock import Mock, patch

from caoatrevido_os.app_store import (
    AppStoreError,
    InstalledApp,
    StoreApp,
)
from caoatrevido_os.cli import TerminalApp
from caoatrevido_os.firebase_client import FirebaseError
from caoatrevido_os.pixlet_go import PixletGoUpdate
from caoatrevido_os.storage import LocalStore
from caoatrevido_os.updater import UpdateError, UpdateInfo
from caoatrevido_os.uscinfo import USCInfoStatus


class FakeFirebaseClient:
    is_authenticated: bool = True
    email: str = "cloud@example.com"
    local_id: str = "firebase-uid-1"

    def __init__(self) -> None:
        self.uploaded_snapshot: Optional[Dict[str, Any]] = None
        self.snapshot_to_download: Optional[Dict[str, Any]] = None
        self.logged_out: bool = False
        self.registered: List[Tuple[str, str]] = []
        self.signed_in: List[Tuple[str, str]] = []
        # C_A Shield device record returned by get_device (None = no
        # record on the server yet) and the devices upserted by the app.
        self.device_record: Optional[Dict[str, Any]] = None
        self.upserted_devices: List[Dict[str, Any]] = []

    def get_device(self, uid: str, device_id: str) -> Optional[Dict[str, Any]]:
        return self.device_record

    def upsert_device(
        self,
        uid: str,
        device_id: str,
        name: str,
        last_seen: str,
        activated: bool,
        os_version: str = "0.1",
    ) -> None:
        self.upserted_devices.append(
            {
                "uid": uid,
                "device_id": device_id,
                "name": name,
                "last_seen": last_seen,
                "activated": activated,
                "os_version": os_version,
            }
        )

    def register(self, email: str, password: str) -> None:
        self.email = email
        self.registered.append((email, password))

    def login(self, email: str, password: str) -> None:
        self.email = email
        if email == "other@example.com":
            self.local_id = "other-firebase-uid"
        self.signed_in.append((email, password))

    def upload_snapshot(self, snapshot: Dict[str, Any]) -> None:
        self.uploaded_snapshot = snapshot

    def download_snapshot(self) -> Optional[Dict[str, Any]]:
        return self.snapshot_to_download

    def logout(self) -> None:
        self.logged_out = True


class FakeFailingFirebaseClient(FakeFirebaseClient):
    """A Firebase client whose sign-in / registration always fails."""

    def login(self, email: str, password: str) -> None:
        raise FirebaseError("Firebase: palavra-passe inválida.")

    def register(self, email: str, password: str) -> None:
        raise FirebaseError("Firebase: registo recusado.")


class TerminalAppTests(unittest.TestCase):
    def test_safety_mode_remains_enabled_after_logout_in_the_same_process(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            app = TerminalApp(
                project_root=Path(temporary_directory),
                input_fn=lambda _prompt: "logout",
                output_fn=lambda _message: None,
            )
            app.safe_mode = True

            self.assertTrue(app._session("test-user"))
            self.assertTrue(app.safe_mode)

    def test_uscinfo_displays_sanitized_public_status(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            output: List[str] = []
            app = TerminalApp(
                project_root=Path(temporary_directory),
                output_fn=output.append,
            )
            status = USCInfoStatus(
                online=True,
                players_now=2,
                motd="Casa &gt; Mundo\n\x1b[31m",
                phase="starting",
                state_label="Online",
                last_updated=1796402509,
            )

            with patch.object(app.uscinfo_client, "fetch_status", return_value=status):
                result = app.engine.execute("USCinfo")
                app.perform_action(result, "test-user")

            self.assertIn("Estado: Online (starting)", output)
            self.assertIn("Jogadores online: 2", output)
            self.assertIn("MOTD: Casa > Mundo [31m", output)
            self.assertTrue(any(line.startswith("Atualizado: ") for line in output))

    def test_paixel_opens_official_chat_and_keeps_question_out_of_browser_request(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            output: List[str] = []
            opened: List[str] = []
            app = TerminalApp(
                project_root=Path(temporary_directory),
                output_fn=output.append,
                browser_open=lambda url: opened.append(url) or True,
            )

            result = app.engine.execute("PAixel Como está?")
            self.assertTrue(app.perform_action(result, "test-user"))

            self.assertEqual(
                opened,
                [
                    "https://pixlet.netlify.app/pixelapps/aplica%C3%A7%C3%B5espremium/"
                    "paixel/html-ai-project/"
                ],
            )
            self.assertTrue(any("A pergunta não foi enviada" in line for line in output))
            self.assertTrue(any("Como está?" in line for line in output))

    def test_workspace_search_is_case_insensitive_and_stays_inside_workspace(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            workspace = root / "data" / "workspace"
            workspace.mkdir(parents=True)
            (workspace / "notes.txt").write_text(
                "first line\nFind the Needle here\n", encoding="utf-8"
            )
            outside = root / "outside.txt"
            outside.write_text("needle outside workspace\n", encoding="utf-8")
            try:
                (workspace / "linked.txt").symlink_to(outside)
            except (OSError, NotImplementedError):
                pass
            output: List[str] = []
            app = TerminalApp(project_root=root, output_fn=output.append)

            app._search_workspace("needle")

            self.assertTrue(any("notes.txt:2: Find the Needle here" in line for line in output))
            self.assertFalse(any("linked.txt" in line or "outside" in line for line in output))

    def test_command_completion_includes_commands_and_common_arguments(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            app = TerminalApp(
                project_root=Path(temporary_directory),
                input_fn=lambda _prompt: "",
                output_fn=lambda _message: None,
            )

            self.assertIn("search", app._completion_candidates("sea"))
            self.assertEqual(app._completion_candidates("load g"), ["guess"])
            self.assertEqual(
                app._completion_candidates("osaccess safety"),
                ["safety-mode"],
            )
            self.assertEqual(
                app._completion_candidates("uscinfo jog"),
                ["jogadores"],
            )
            self.assertEqual(
                app._completion_candidates("appstore "),
                ["list", "installed", "install"],
            )
            self.assertIn(
                "calculator",
                app._completion_candidates("appstore install cal"),
            )

    def test_appstore_listing_and_install_confirmation(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            output: List[str] = []
            app = TerminalApp(
                project_root=Path(temporary_directory),
                input_fn=lambda _prompt: "sim",
                output_fn=output.append,
            )
            with patch.object(
                app.app_store,
                "published_catalog",
                return_value={
                    "calculator": StoreApp(
                        "calculator",
                        "Calculadora científica",
                        "Calculadora para o desktop.",
                    ),
                    "community_app": StoreApp(
                        "community_app",
                        "Community App",
                        "A published community app.",
                    ),
                },
            ), patch.object(
                app.app_store,
                "installed_apps",
                return_value={},
            ):
                app.perform_action(app.engine.execute("appstore list"), "test-user")
            self.assertTrue(any("calculator" in line for line in output))
            self.assertTrue(
                any(
                    "community_app" in line
                    and "disponível" in line
                    for line in output
                )
            )
            self.assertTrue(any("a aguardar publicação" in line for line in output))

            output.clear()
            installed = SimpleNamespace(name="Calculadora", version="1.2.0")
            with patch.object(
                app.app_store, "install", return_value=installed
            ) as install:
                app.perform_action(
                    app.engine.execute("appstore install calculator"), "test-user"
                )
            install.assert_called_once_with("calculator", output.append)
            self.assertTrue(any("não é uma sandbox" in line for line in output))
            self.assertTrue(any("1.2.0 instalada" in line for line in output))

    def test_appstore_install_can_be_cancelled_before_download(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            output: List[str] = []
            app = TerminalApp(
                project_root=Path(temporary_directory),
                input_fn=lambda _prompt: "n",
                output_fn=output.append,
            )
            with patch.object(app.app_store, "install") as install:
                app.perform_action(
                    app.engine.execute("appstore install calculator"), "test-user"
                )
            install.assert_not_called()
            self.assertIn("Instalação cancelada.", output)

    def test_update_check_hands_off_to_the_update_supervisor(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            output: List[str] = []
            app = TerminalApp(
                project_root=Path(temporary_directory),
                input_fn=lambda _prompt: "s",
                output_fn=output.append,
            )
            update = UpdateInfo("c" * 40, {"main.py": "d" * 40}, ["main.py"])

            with patch.object(app.updater, "check", return_value=update), patch.object(
                app, "start_update_supervisor", return_value=True
            ) as start_supervisor:
                result = app.engine.execute("update_check")
                should_continue = app.perform_action(result, "test-user")

            self.assertFalse(should_continue)
            start_supervisor.assert_called_once_with()
            self.assertTrue(any("Atualizar C_A OS" in line for line in output))

    def test_start_update_supervisor_closes_managed_apps_and_starts_helper(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            output: List[str] = []
            app = TerminalApp(
                project_root=Path(temporary_directory),
                output_fn=output.append,
            )
            with patch.object(
                app.app_store, "terminate_running_apps", return_value=2
            ) as close_apps, patch.object(
                app, "_terminate_pixlet_go_process"
            ) as close_pixlet, patch(
                "caoatrevido_os.cli.subprocess.Popen"
            ) as popen:
                self.assertTrue(app.start_update_supervisor())

            close_apps.assert_called_once_with()
            close_pixlet.assert_called_once_with()
            command = popen.call_args.args[0]
            self.assertIn("caoatrevido_os.update_supervisor", command)
            self.assertIn("--restart-terminal", command)
            self.assertTrue(any("2 app(s)" in line for line in output))

    def test_start_update_supervisor_is_blocked_in_safe_mode(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            output: List[str] = []
            app = TerminalApp(
                project_root=Path(temporary_directory),
                output_fn=output.append,
            )
            app.safe_mode = True

            with patch.object(app.app_store, "terminate_running_apps") as terminate_apps, patch(
                "caoatrevido_os.cli.subprocess.Popen"
            ) as popen:
                self.assertFalse(app.start_update_supervisor())

            terminate_apps.assert_not_called()
            popen.assert_not_called()
            self.assertTrue(
                any("modo de segurança" in line.casefold() for line in output)
            )

    def test_update_shutdown_terminates_each_tracked_pixlet_process(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            app = TerminalApp(project_root=Path(temporary_directory))
            processes = [Mock(), Mock()]
            for process in processes:
                process.poll.side_effect = [None, 0]
                process.wait.return_value = 0
            app._pixlet_go_processes = processes

            app._terminate_pixlet_go_process()

            for process in processes:
                process.terminate.assert_called_once_with()
                process.wait.assert_called_once_with(timeout=3)
            self.assertEqual(app._pixlet_go_processes, [])

    def test_terminal_displays_and_clears_the_supervisor_summary(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            summary_path = root / "data" / "update-summary.txt"
            summary_path.parent.mkdir()
            summary_path.write_text("Update completed.", encoding="utf-8")
            output: List[str] = []
            app = TerminalApp(project_root=root, output_fn=output.append)

            app._show_update_summary()

            self.assertIn("Resumo do gestor de atualização:\nUpdate completed.", output)
            self.assertFalse(summary_path.exists())

    def test_update_check_also_installs_pixlet_go_updates(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            output: List[str] = []
            app = TerminalApp(
                project_root=Path(temporary_directory),
                output_fn=output.append,
            )
            os_update = UpdateInfo("c" * 40, {}, [])
            browser_update = PixletGoUpdate("e" * 40, True)

            with patch.object(app.updater, "check", return_value=os_update), patch.object(
                app.updater, "install", return_value=1
            ), patch.object(
                app.pixlet_go_updater, "is_installed", return_value=True
            ), patch.object(
                app.pixlet_go_updater, "check", return_value=browser_update
            ), patch.object(
                app.pixlet_go_updater, "install", return_value=4
            ) as browser_install:
                app.perform_action(app.engine.execute("update_check"), "test-user")

            browser_install.assert_called_once_with(browser_update, output.append)
            self.assertTrue(any("Pixlet-Go atualizado" in line for line in output))

    def test_open_pixlet_go_installs_first_run_before_launching(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            output: List[str] = []
            app = TerminalApp(
                project_root=Path(temporary_directory),
                output_fn=output.append,
            )
            browser_update = PixletGoUpdate("f" * 40, True)

            with patch.object(
                app.pixlet_go_updater, "is_installed", return_value=False
            ), patch.object(
                app.pixlet_go_updater, "check", return_value=browser_update
            ), patch.object(
                app.pixlet_go_updater, "install", return_value=4
            ) as install, patch.object(
                app.pixlet_go_updater, "launch"
            ) as launch:
                app.open_pixlet_go()

            install.assert_called_once_with(browser_update, output.append)
            launch.assert_called_once_with()
            self.assertIn("Pixlet-Go foi iniciado.", output)

    def test_history_command_displays_recent_saved_commands(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            output: List[str] = []
            app = TerminalApp(
                project_root=Path(temporary_directory),
                output_fn=output.append,
            )
            app.store.add_history("test-user", "help", "Comandos disponíveis")

            result = app.engine.execute("history 5")
            app.perform_action(result, "test-user")

            self.assertIn("Histórico recente:", output)
            self.assertIn("> help", output)
            self.assertIn("Comandos disponíveis", output)

    def test_startup_notifies_when_github_has_new_application_files(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            output: List[str] = []
            app = TerminalApp(
                project_root=Path(temporary_directory),
                output_fn=output.append,
            )
            update = UpdateInfo("e" * 40, {"main.py": "f" * 40}, ["main.py"])

            with patch.object(app.updater, "check", return_value=update):
                app.notify_if_update_available()

            self.assertTrue(app.os_update_available)
            self.assertEqual(app.os_update_commit, update.commit)
            self.assertTrue(
                any("Nova atualização do C_A OS disponível" in line for line in output)
            )

    def test_startup_checks_pixlet_go_even_if_os_update_check_fails(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            output: List[str] = []
            app = TerminalApp(
                project_root=Path(temporary_directory),
                output_fn=output.append,
            )
            browser_update = PixletGoUpdate("a" * 40, True)

            with patch.object(
                app.updater, "check", side_effect=UpdateError("offline")
            ), patch.object(
                app.pixlet_go_updater, "is_installed", return_value=True
            ), patch.object(
                app.pixlet_go_updater, "check", return_value=browser_update
            ):
                app.notify_if_update_available()

            self.assertTrue(
                any(
                    "Não foi possível verificar atualizações" in line
                    for line in output
                )
            )
            self.assertTrue(any("Nova atualização do Pixlet-Go" in line for line in output))

    def test_winaccess_runs_windows_command_and_displays_output(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            output: List[str] = []
            app = TerminalApp(
                project_root=Path(temporary_directory),
                output_fn=output.append,
            )
            result = app.engine.execute("winaccess echo hello")
            completed = subprocess.CompletedProcess(
                args="echo hello", returncode=0, stdout="hello\r\n"
            )

            with patch("caoatrevido_os.cli.os.name", "nt"), patch(
                "caoatrevido_os.cli.subprocess.run", return_value=completed
            ) as run:
                app.perform_action(result, "test-user")

            self.assertIn("hello", output[-1])
            self.assertTrue(run.call_args.kwargs["shell"])
            self.assertEqual(run.call_args.kwargs["timeout"], 30)

    def test_winaccess_command_is_redacted_from_persisted_history(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            commands = iter(["winaccess echo private-value", "off"])
            app = TerminalApp(
                project_root=Path(temporary_directory),
                input_fn=lambda _prompt: next(commands),
                output_fn=lambda _message: None,
            )
            completed = subprocess.CompletedProcess(
                args="echo private-value", returncode=0, stdout=""
            )

            with patch("caoatrevido_os.cli.os.name", "nt"), patch(
                "caoatrevido_os.cli.subprocess.run", return_value=completed
            ):
                app._session("test-user")

            history = app.store.get_history("test-user")
            self.assertIn("winaccess [comando Windows]", [item[0] for item in history])
            self.assertNotIn(
                "private-value", "\n".join(command for command, _ in history)
            )

    def test_first_run_registers_firebase_account_without_local_password(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            store = LocalStore(root / "data" / "caoatrevido.db")
            # First run: local user first, then Firebase registration.
            # Passwords in order: local, local confirm, Firebase, Firebase
            # confirm. There are no activation tokens any more: signing
            # in activates the device through its C_A Shield record.
            inputs = iter(["miguel", "2", "admin@example.com", "help", "off"])
            passwords = iter(
                ["correct-horse", "correct-horse", "correct-horse", "correct-horse"]
            )
            output = []
            firebase = FakeFirebaseClient()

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
                firebase_client=firebase,
            )

            app.run()

            self.assertEqual(firebase.registered, [("admin@example.com", "correct-horse")])
            self.assertTrue(store.has_accounts())
            self.assertTrue(store.verify_account("miguel", "correct-horse"))
            self.assertNotIn("correct-horse", "\n".join(output))
            self.assertTrue(store.is_activated())
            # The device registered itself on the server, activated.
            self.assertEqual(len(firebase.upserted_devices), 1)
            self.assertTrue(firebase.upserted_devices[0]["activated"])
            self.assertTrue(
                any(item.startswith("Comandos disponíveis:") for item in output)
            )
            self.assertEqual(
                [command for command, _ in store.get_history("firebase-uid-1")],
                ["help", "off"],
            )

    def test_admin_account_activates_device_like_any_account(self):
        # The admin token bypass is gone with the token system: the admin
        # account activates its device through the C_A Shield record,
        # exactly like any other account. _is_admin_account still exists,
        # but only the desktop uses it, for the App Store publisher button.
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            (root / "admin_email.txt").write_text(
                "misha14@outlook.pt\n", encoding="utf-8"
            )
            admin_firebase = FakeFirebaseClient()
            admin_firebase.email = "MISHA14@OUTLOOK.PT"
            admin_app = TerminalApp(
                project_root=root,
                firebase_client=admin_firebase,
            )

            self.assertTrue(admin_app._is_admin_account())
            admin_app._activate_if_needed()

            self.assertTrue(admin_app.store.is_activated())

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
                firebase_client=FakeFirebaseClient(),
            )
            app.run()

            self.assertIn("Sessão encerrada.", output)

    def test_missing_firebase_config_can_start_an_offline_session(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            inputs = iter(["wiki CAO26x00007", "s", "help", "off"])
            output = []
            app = TerminalApp(
                project_root=Path(temporary_directory),
                input_fn=lambda _prompt: next(inputs),
                output_fn=output.append,
            )
            # A local account already exists, so first-run setup is skipped.
            app.store.create_account("admin", "correct-horse")

            app.run()

            self.assertTrue(any("CAO26x00007" in line for line in output))
            self.assertTrue(any("Sessão offline iniciada" in line for line in output))
            history = app.store.get_history("offline")
            self.assertTrue(
                any(
                    command == "help" and "Comandos disponíveis:" in result
                    for command, result in history
                )
            )
            self.assertFalse(app.store.is_activated())

    def test_start_os_is_unknown_and_open_desktop_dispatches_to_the_ui_handler(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            actions = []
            app = TerminalApp(
                project_root=Path(temporary_directory),
                ui_action_fn=actions.append,
            )
            result = app.engine.execute("start os")

            self.assertIsNone(result.action)
            self.assertIn("Comando desconhecido", result.output)
            self.assertTrue(app.perform_action(result, "offline"))
            self.assertEqual(actions, [])

            self.assertTrue(app.open_desktop())
            self.assertEqual(actions, ["open_desktop"])
            self.assertFalse(
                TerminalApp(
                    project_root=Path(temporary_directory),
                ).open_desktop()
            )

    def test_first_run_creates_a_local_user_before_firebase_login(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            inputs = iter(["miguel", "1", "cloud@example.com"])
            passwords = iter(["correct-horse", "correct-horse", "cloud-password"])
            output = []
            firebase = FakeFirebaseClient()
            # The server record says this device was activated;
            # the local flag alone is never trusted.
            firebase.device_record = {"activated": True, "revoked": False}
            app = TerminalApp(
                project_root=root,
                input_fn=lambda _prompt: next(inputs),
                password_fn=lambda _prompt: next(passwords),
                output_fn=output.append,
                firebase_client=firebase,
            )
            app.store.activate()

            self.assertEqual(app._login(), "firebase-uid-1")
            self.assertTrue(app.store.has_accounts())
            self.assertTrue(app.store.verify_account("miguel", "correct-horse"))
            self.assertTrue(
                any("Utilizador local 'miguel' criado" in line for line in output)
            )
            self.assertNotIn("correct-horse", "\n".join(output))

    def test_first_run_is_skipped_when_a_local_account_already_exists(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            inputs = iter(["1", "cloud@example.com"])
            output = []
            firebase = FakeFirebaseClient()
            # The server record says this device was activated;
            # the local flag alone is never trusted.
            firebase.device_record = {"activated": True, "revoked": False}
            app = TerminalApp(
                project_root=Path(temporary_directory),
                input_fn=lambda _prompt: next(inputs),
                password_fn=lambda _prompt: "cloud-password",
                output_fn=output.append,
                firebase_client=firebase,
            )
            app.store.create_account("admin", "correct-horse")
            app.store.activate()

            self.assertEqual(app._login(), "firebase-uid-1")
            self.assertFalse(
                any("instalação nova" in line for line in output)
            )

    def test_first_run_rejects_mismatched_and_short_local_passwords(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            # One username prompt per setup attempt (mismatch, short, valid),
            # then the Firebase mode and email.
            inputs = iter(["miguel", "miguel", "miguel", "1", "cloud@example.com"])
            # First attempt: mismatched confirmation; second: short
            # password; third: a valid one.
            passwords = iter(
                [
                    "correct-horse",
                    "different-horse",
                    "short",
                    "short",
                    "correct-horse",
                    "correct-horse",
                    "cloud-password",
                ]
            )
            output = []
            firebase = FakeFirebaseClient()
            # The server record says this device was activated;
            # the local flag alone is never trusted.
            firebase.device_record = {"activated": True, "revoked": False}
            app = TerminalApp(
                project_root=Path(temporary_directory),
                input_fn=lambda _prompt: next(inputs),
                password_fn=lambda _prompt: next(passwords),
                output_fn=output.append,
                firebase_client=firebase,
            )
            app.store.activate()

            self.assertEqual(app._login(), "firebase-uid-1")
            self.assertTrue(app.store.verify_account("miguel", "correct-horse"))
            self.assertTrue(
                any("não coincidem" in line for line in output)
            )

    def test_firebase_registration_rejects_a_short_password(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            inputs = iter(
                ["2", "new@example.com", "2", "new@example.com"]
            )
            passwords = iter(
                ["short", "short", "correct-horse-123", "correct-horse-123"]
            )
            output = []
            firebase = FakeFirebaseClient()
            # The server record says this device was activated;
            # the local flag alone is never trusted.
            firebase.device_record = {"activated": True, "revoked": False}
            app = TerminalApp(
                project_root=Path(temporary_directory),
                input_fn=lambda _prompt: next(inputs),
                password_fn=lambda _prompt: next(passwords),
                output_fn=output.append,
                firebase_client=firebase,
            )
            app.store.create_account("admin", "correct-horse")
            app.store.activate()

            self.assertEqual(app._login(), "firebase-uid-1")
            self.assertEqual(
                firebase.registered, [("new@example.com", "correct-horse-123")]
            )
            self.assertTrue(
                any("pelo menos 12 caracteres" in line for line in output)
            )
            self.assertNotIn("correct-horse-123", "\n".join(output))

    def test_cloud_register_rejects_a_short_password(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            passwords = iter(["short", "short"])
            output = []
            firebase = FakeFirebaseClient()
            app = TerminalApp(
                project_root=Path(temporary_directory),
                password_fn=lambda _prompt: next(passwords),
                output_fn=output.append,
                firebase_client=firebase,
            )

            app._cloud_authenticate("cloud_register:new@example.com")

            self.assertEqual(firebase.registered, [])
            self.assertTrue(
                any("pelo menos 12 caracteres" in line for line in output)
            )

    def test_failed_firebase_logins_lock_out_after_five_attempts(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            inputs = iter(
                ["1", "user@example.com"] * 5
            )
            output = []
            firebase = FakeFailingFirebaseClient()
            app = TerminalApp(
                project_root=Path(temporary_directory),
                input_fn=lambda _prompt: next(inputs),
                password_fn=lambda _prompt: "wrong-password",
                output_fn=output.append,
                firebase_client=firebase,
            )
            app.store.create_account("admin", "correct-horse")

            self.assertIsNone(app._login())
            self.assertEqual(app._failed_firebase_logins, 5)
            self.assertTrue(
                any("Demasiadas tentativas falhadas" in line for line in output)
            )
            self.assertTrue(
                any("tenta novamente mais tarde" in line for line in output)
            )

    def test_desktop_opens_automatically_after_login_when_enabled(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            actions = []
            inputs = iter(["1", "cloud@example.com", "off"])
            output = []
            firebase = FakeFirebaseClient()
            # The server record says this device was activated;
            # the local flag alone is never trusted.
            firebase.device_record = {"activated": True, "revoked": False}
            app = TerminalApp(
                project_root=Path(temporary_directory),
                input_fn=lambda _prompt: next(inputs),
                password_fn=lambda _prompt: "cloud-password",
                output_fn=output.append,
                firebase_client=firebase,
                ui_action_fn=actions.append,
                desktop_on_login=True,
            )
            app.store.create_account("admin", "correct-horse")
            app.store.activate()

            app.run()

            self.assertEqual(actions, ["open_desktop"])

    def test_desktop_does_not_open_automatically_in_terminal_mode(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            actions = []
            inputs = iter(["1", "cloud@example.com", "off"])
            output = []
            firebase = FakeFirebaseClient()
            # The server record says this device was activated;
            # the local flag alone is never trusted.
            firebase.device_record = {"activated": True, "revoked": False}
            app = TerminalApp(
                project_root=Path(temporary_directory),
                input_fn=lambda _prompt: next(inputs),
                password_fn=lambda _prompt: "cloud-password",
                output_fn=output.append,
                firebase_client=firebase,
                ui_action_fn=actions.append,
            )
            app.store.create_account("admin", "correct-horse")
            app.store.activate()

            app.run()

            self.assertEqual(actions, [])

    def test_cloud_snapshot_contains_text_files_and_history_but_not_local_account_data(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            store = LocalStore(root / "data" / "caoatrevido.db")
            store.create_account("admin", "correct-horse")
            store.add_history("admin", "help", "Comandos")
            (root / "data" / "workspace").mkdir(parents=True)
            (root / "data" / "workspace" / "nota.txt").write_text(
                "nota cloud", encoding="utf-8"
            )
            (root / "data" / "workspace" / "manual.md").write_text(
                "not synced", encoding="utf-8"
            )
            (root / "data" / "workspace" / "todo.txt").write_text(
                "buy milk", encoding="utf-8"
            )
            firebase = FakeFirebaseClient()
            app = TerminalApp(project_root=root, store=store, firebase_client=firebase)

            app._cloud_backup("admin")

            self.assertEqual(firebase.uploaded_snapshot["version"], 2)
            self.assertEqual(
                firebase.uploaded_snapshot["files"],
                [
                    {"path": "nota.txt", "content": "nota cloud"},
                    {"path": "todo.txt", "content": "buy milk"},
                ],
            )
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

    def test_cloud_restore_writes_safe_nested_text_files_and_keeps_extra_local_files(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            store = LocalStore(root / "data" / "caoatrevido.db")
            (root / "data" / "workspace").mkdir(parents=True)
            (root / "data" / "workspace" / "keep.txt").write_text(
                "local extra", encoding="utf-8"
            )
            firebase = FakeFirebaseClient()
            firebase.snapshot_to_download = {
                "version": 2,
                "files": [
                    {"path": "docs/nota.txt", "content": "remote note"},
                    {"path": "../outside.txt", "content": "unsafe"},
                ],
                "history": [],
            }
            app = TerminalApp(project_root=root, store=store, firebase_client=firebase)

            app._cloud_restore("firebase-uid-1")

            self.assertFalse((root / "data" / "outside.txt").exists())
            self.assertTrue(
                (root / "data" / "workspace" / "keep.txt").exists()
            )
            self.assertFalse(
                (root / "data" / "workspace" / "docs" / "nota.txt").exists()
            )

    def test_cloud_restore_accepts_safe_v2_nested_text_file(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            store = LocalStore(root / "data" / "caoatrevido.db")
            (root / "data" / "workspace").mkdir(parents=True)
            (root / "data" / "workspace" / "local-only.txt").write_text(
                "keep me", encoding="utf-8"
            )
            firebase = FakeFirebaseClient()
            firebase.snapshot_to_download = {
                "version": 2,
                "files": [{"path": "docs/nota.txt", "content": "remote note"}],
                "history": [],
            }
            app = TerminalApp(project_root=root, store=store, firebase_client=firebase)

            app._cloud_restore("firebase-uid-1")

            self.assertEqual(
                (root / "data" / "workspace" / "docs" / "nota.txt").read_text(
                    encoding="utf-8"
                ),
                "remote note",
            )
            self.assertEqual(
                (root / "data" / "workspace" / "local-only.txt").read_text(
                    encoding="utf-8"
                ),
                "keep me",
            )

    def test_wiki_command_is_available_before_firebase_login(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            firebase = FakeFirebaseClient()
            inputs = iter(["wiki CAO26x00007", "1", "cloud@example.com"])
            output = []
            app = TerminalApp(
                project_root=Path(temporary_directory),
                input_fn=lambda _prompt: next(inputs),
                password_fn=lambda _prompt: "cloud-password",
                output_fn=output.append,
                firebase_client=firebase,
            )
            # A local account already exists, so first-run setup is skipped.
            app.store.create_account("admin", "correct-horse")
            app.store.activate()
            # The server record says this device was activated.
            firebase.device_record = {"activated": True, "revoked": False}

            self.assertEqual(app._login(), "firebase-uid-1")
            self.assertTrue(any("CAO26x00007" in line for line in output))
            self.assertTrue(any("Como resolver:" in line for line in output))

    def test_cloud_login_activates_once_after_firebase_password(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            firebase = FakeFirebaseClient()
            secrets = iter(["cloud-password"])
            output = []
            app = TerminalApp(
                project_root=Path(temporary_directory),
                password_fn=lambda _prompt: next(secrets),
                output_fn=output.append,
                firebase_client=firebase,
            )

            app._cloud_authenticate("cloud_login:cloud@example.com")

            self.assertEqual(firebase.signed_in, [("cloud@example.com", "cloud-password")])
            self.assertNotIn("cloud-password", "\n".join(output))
            self.assertTrue(app.store.is_activated())

    def test_cloud_login_cannot_switch_the_active_local_session_uid(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            firebase = FakeFirebaseClient()
            output = []
            app = TerminalApp(
                project_root=Path(temporary_directory),
                password_fn=lambda _prompt: "other-password",
                output_fn=output.append,
                firebase_client=firebase,
            )
            app.current_user_id = "firebase-uid-1"

            app._cloud_authenticate("cloud_login:other@example.com")

            self.assertTrue(firebase.logged_out)
            self.assertTrue(any("outra conta Firebase" in line for line in output))

    def test_activation_state_persists_via_server_record(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            firebase = FakeFirebaseClient()
            app = TerminalApp(
                project_root=Path(temporary_directory),
                password_fn=lambda _prompt: self.fail("no prompt must be requested"),
                firebase_client=firebase,
            )

            app.store.activate()
            # Activation is server-authoritative: the local flag is only
            # honoured when the server record also says this device was
            # activated. No prompt of any kind is requested.
            firebase.device_record = {"activated": True, "revoked": False}
            app._activate_if_needed()

            reopened_store = LocalStore(Path(temporary_directory) / "data" / "caoatrevido.db")
            self.assertTrue(reopened_store.is_activated())

    def test_activation_without_a_server_record_activates_a_new_device(self):
        # A device with no server record yet is a new device: signing in
        # activates it through its C_A Shield record, with no tokens.
        with tempfile.TemporaryDirectory() as temporary_directory:
            firebase = FakeFirebaseClient()
            firebase.device_record = None
            app = TerminalApp(
                project_root=Path(temporary_directory),
                password_fn=lambda _prompt: self.fail("no prompt must be requested"),
                firebase_client=firebase,
            )

            app._activate_if_needed()

            self.assertTrue(app.store.is_activated())

    def test_activation_fails_closed_when_the_server_cannot_be_read(self):
        # If the device record cannot be read at all, activation fails
        # instead of trusting the local flag alone.
        with tempfile.TemporaryDirectory() as temporary_directory:
            firebase = FakeFirebaseClient()
            firebase.device_record = {"activated": True, "revoked": False}
            app = TerminalApp(
                project_root=Path(temporary_directory),
                firebase_client=firebase,
            )
            app.store.activate()

            def _raise(_uid, _device_id):
                raise FirebaseError("HTTP 403: PERMISSION_DENIED")

            firebase.get_device = _raise  # type: ignore[method-assign]

            with self.assertRaises(FirebaseError):
                app._activate_if_needed()

    def test_saving_note_uploads_text_snapshot_when_firebase_is_authenticated(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            firebase = FakeFirebaseClient()
            inputs = iter(["linha local", ".save"])
            output = []
            app = TerminalApp(
                project_root=root,
                input_fn=lambda _prompt: next(inputs),
                output_fn=output.append,
                firebase_client=firebase,
            )

            app._edit_note("firebase-uid-1")

            self.assertEqual(
                firebase.uploaded_snapshot["files"],
                [{"path": "nota.txt", "content": "linha local\n"}],
            )


class FakePendingInstallFirebaseClient(FakeFirebaseClient):
    """Fake client with a pending-install queue from the site."""

    def __init__(self) -> None:
        super().__init__()
        self.pending_requests: List[Dict[str, str]] = []
        self.deleted_requests: List[str] = []
        self.failed_requests: List[Tuple[str, str]] = []

    def list_pending_installs(self, uid: str) -> List[Dict[str, str]]:
        del uid
        return list(self.pending_requests)

    def delete_pending_install(self, uid: str, app_id: str) -> None:
        del uid
        self.deleted_requests.append(app_id)

    def mark_pending_install_failed(
        self, uid: str, app_id: str, error: str
    ) -> None:
        del uid
        self.failed_requests.append((app_id, error))


class FakeAppStore:
    """Fake store that records installs instead of downloading."""

    def __init__(self, fail_ids=()) -> None:
        self.installed: List[str] = []
        self.fail_ids = set(fail_ids)

    def install(self, app_id: str, output_fn=None) -> InstalledApp:
        del output_fn
        if app_id in self.fail_ids:
            raise AppStoreError("falha simulada")
        self.installed.append(app_id)
        return InstalledApp(app_id, app_id, "1.0", "a" * 40, "main.py")


class PendingInstallProcessingTests(unittest.TestCase):
    def _make_app(self, directory, firebase=None, app_store=None):
        output: List[str] = []
        app = TerminalApp(
            project_root=Path(directory),
            output_fn=output.append,
            firebase_client=firebase,
        )
        if app_store is not None:
            app.app_store = app_store
        return app, output

    def test_pending_install_is_installed_and_cleared(self):
        with tempfile.TemporaryDirectory() as directory:
            firebase = FakePendingInstallFirebaseClient()
            firebase.pending_requests = [
                {"appId": "calculator", "status": "pending", "error": ""}
            ]
            store = FakeAppStore()
            app, output = self._make_app(directory, firebase, store)

            app.process_pending_installs()

            self.assertEqual(store.installed, ["calculator"])
            self.assertEqual(firebase.deleted_requests, ["calculator"])
            self.assertEqual(firebase.failed_requests, [])
            self.assertTrue(
                any("instalada (pedido do site)" in line for line in output)
            )

    def test_unknown_app_id_is_ignored_and_cleared_without_installing(self):
        with tempfile.TemporaryDirectory() as directory:
            firebase = FakePendingInstallFirebaseClient()
            firebase.pending_requests = [
                {"appId": "notanapp", "status": "pending", "error": ""},
                {"appId": "../escape", "status": "pending", "error": ""},
            ]
            store = FakeAppStore()
            app, output = self._make_app(directory, firebase, store)

            app.process_pending_installs()

            self.assertEqual(store.installed, [])
            self.assertEqual(
                firebase.deleted_requests, ["notanapp", "../escape"]
            )
            self.assertTrue(
                any("desconhecida" in line for line in output)
            )

    def test_failed_install_is_marked_failed_not_cleared(self):
        with tempfile.TemporaryDirectory() as directory:
            firebase = FakePendingInstallFirebaseClient()
            firebase.pending_requests = [
                {"appId": "calculator", "status": "pending", "error": ""}
            ]
            store = FakeAppStore(fail_ids={"calculator"})
            app, output = self._make_app(directory, firebase, store)

            app.process_pending_installs()

            self.assertEqual(store.installed, [])
            self.assertEqual(firebase.deleted_requests, [])
            self.assertEqual(len(firebase.failed_requests), 1)
            self.assertEqual(firebase.failed_requests[0][0], "calculator")
            self.assertTrue(any("falha ao instalar" in line for line in output))

    def test_failed_request_is_not_reattempted(self):
        with tempfile.TemporaryDirectory() as directory:
            firebase = FakePendingInstallFirebaseClient()
            firebase.pending_requests = [
                {
                    "appId": "calculator",
                    "status": "failed",
                    "error": "falha simulada",
                }
            ]
            store = FakeAppStore()
            app, _output = self._make_app(directory, firebase, store)

            app.process_pending_installs()

            self.assertEqual(store.installed, [])
            self.assertEqual(firebase.deleted_requests, [])
            self.assertEqual(firebase.failed_requests, [])

    def test_no_firebase_client_and_broken_queue_are_silent_noops(self):
        with tempfile.TemporaryDirectory() as directory:
            app, output = self._make_app(directory, firebase=None)
            app.process_pending_installs()
            self.assertEqual(output, [])

            class BrokenClient(FakePendingInstallFirebaseClient):
                def list_pending_installs(self, uid: str):
                    raise FirebaseError("Firebase: indisponível.")

            app, output = self._make_app(
                directory, BrokenClient(), FakeAppStore()
            )
            app.process_pending_installs()
            self.assertEqual(output, [])


if __name__ == "__main__":
    unittest.main()