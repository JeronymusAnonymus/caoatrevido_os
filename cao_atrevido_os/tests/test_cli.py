import json
import os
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
from caoatrevido_os.commands import CommandEngine
from caoatrevido_os.firebase_client import FirebaseError
from caoatrevido_os.pixlet_go import PixletGoUpdate
from caoatrevido_os.storage import LocalStore
from caoatrevido_os.updater import UpdateError, UpdateInfo
from caoatrevido_os.uscinfo import USCInfoStatus


class FakeRealtimeDatabase:
    """An in-memory Realtime Database for multiplayer/chat tests.

    Paths are plain dicts keyed by their JSON path; ``post``
    returns a deterministic push key. ``configured`` is False
    when the test wants the "database not configured" path.
    """

    def __init__(self, configured: bool = True) -> None:
        self._configured = configured
        self.store: Dict[str, Any] = {}
        self._push_count = 0

    @property
    def configured(self) -> bool:
        return self._configured

    def get(self, path: str, query: Optional[Dict[str, str]] = None) -> Any:
        if not self._configured:
            from caoatrevido_os.realtime import RTDBError

            raise RTDBError("A Realtime Database ainda não está configurada.")
        if path in self.store:
            result = self.store[path]
        else:
            # The real database returns a whole subtree as a dict;
            # rebuild it from the stored child paths.
            prefix = path.rstrip("/") + "/"
            children: Dict[str, Any] = {}
            for key, value in self.store.items():
                if key.startswith(prefix):
                    rest = key[len(prefix):]
                    if "/" not in rest:
                        children[rest] = value
            result = children or None
        if query and isinstance(result, dict):
            # orderBy="$key" + limitToLast=N returns the last N
            # children by (chronological) push id, oldest first.
            try:
                limit = int(query.get("limitToLast", "0"))
            except (TypeError, ValueError):
                limit = 0
            if limit > 0:
                keys = sorted(result)[:]
                result = {key: result[key] for key in keys[-limit:]}
        return result

    def put(self, path: str, value: Any) -> Any:
        if not self._configured:
            from caoatrevido_os.realtime import RTDBError

            raise RTDBError("A Realtime Database ainda não está configurada.")
        self.store[path] = value
        return value

    def patch(self, path: str, value: Any) -> Any:
        if not self._configured:
            from caoatrevido_os.realtime import RTDBError

            raise RTDBError("A Realtime Database ainda não está configurada.")
        current = self.store.get(path)
        if isinstance(current, dict) and isinstance(value, dict):
            merged = dict(current)
            merged.update(value)
            self.store[path] = merged
            return merged
        self.store[path] = value
        return value

    def post(self, path: str, value: Any) -> str:
        if not self._configured:
            from caoatrevido_os.realtime import RTDBError

            raise RTDBError("A Realtime Database ainda não está configurada.")
        self._push_count += 1
        # Zero-padded so the keys sort chronologically, like real
        # RTDB push ids do.
        key = "-Npush" + str(self._push_count).zfill(4)
        children = self.store.get(path)
        if not isinstance(children, dict):
            children = {}
        children[key] = value
        self.store[path] = children
        return key

    def delete(self, path: str) -> None:
        self.store.pop(path, None)


class FakeFirebaseClient:
    is_authenticated: bool = True
    email: str = "cloud@example.com"
    local_id: str = "firebase-uid-1"

    def __init__(self) -> None:
        self.realtime_database = FakeRealtimeDatabase()
        self.realtime_configured = True
        self.uploaded_snapshot: Optional[Dict[str, Any]] = None
        self.snapshot_to_download: Optional[Dict[str, Any]] = None
        self.logged_out: bool = False
        self.registered: List[Tuple[str, str]] = []
        self.signed_in: List[Tuple[str, str]] = []
        # C_A Shield device record returned by get_device (None = no
        # record on the server yet) and the devices upserted by the app.
        self.device_record: Optional[Dict[str, Any]] = None
        self.upserted_devices: List[Dict[str, Any]] = []
        # Access-log entries written by log_access, and entries
        # returned by list_access_log.
        self.access_log_written: List[Dict[str, Any]] = []
        self.access_log_entries: List[Dict[str, Any]] = []
        # Language: the per-account setting, the writes recorded,
        # and an error that makes reads/writes fail.
        self.language_setting: Optional[str] = None
        self.language_written: List[Tuple[str, str]] = []
        self.language_setting_error: Optional[Exception] = None
        # Login approval: the setting the OS reads, the decision
        # the site returns, and the requests it created/deleted.
        self.approval_setting: Optional[bool] = None
        self.auth_mode_setting: Optional[str] = None
        self.approval_status = "approved"
        self.approval_device_override: Optional[str] = None
        self.approval_setting_error: Optional[Exception] = None
        self.approval_create_error: Optional[Exception] = None
        self._created_approval_device: Optional[str] = None
        self.created_approvals: List[Dict[str, Any]] = []
        self.deleted_approvals: List[str] = []
        # Punishments and hack warnings: one record per punished
        # user, the devices a ban revokes, and the warnings the
        # admin lists. punishment_error makes get_punishment fail,
        # to test the fail-open rule.
        self.punishments: Dict[str, Dict[str, Any]] = {}
        self.punishment_error: Optional[Exception] = None
        # Friendships: one shared record per friendship, keyed by
        # userA_userB. The fake's local_id is the requester in
        # send/friendship_exists; list_friendships returns every
        # record (the terminal filters by the signed-in user).
        self.friendships: Dict[str, Dict[str, Any]] = {}
        # Installed apps: one record per (app, device).
        self.installed_app_records: Dict[str, Dict[str, Any]] = {}
        self.hack_warnings: List[Dict[str, Any]] = []
        self.devices: List[Dict[str, Any]] = []
        self.revoked_devices: List[str] = []
        self.premium_deleted: List[str] = []
        # The @nick registry: nick -> owner UID.
        self.nicks: Dict[str, str] = {}
        # Push notifications: the settings/push document the OS
        # reads (None = notifications never enabled) and the
        # security alerts it records.
        self.push_settings: Optional[Dict[str, Any]] = None
        self.push_settings_error: Optional[Exception] = None
        # Friend/message notification inbox: entries other users
        # left for me (list_notifications), entries I left for
        # others (write_notification), and notifiedAt marks.
        self.notifications: List[Dict[str, Any]] = []
        self.notifications_written: List[Dict[str, Any]] = []
        self.notifications_error: Optional[Exception] = None
        self.notifications_marked: List[str] = []
        self.security_alerts: List[Dict[str, Any]] = []
        self.security_alert_error: Optional[Exception] = None
        self.alert_documents: List[Dict[str, Any]] = []
        self.approval_documents: List[Dict[str, Any]] = []

    def realtime(self) -> FakeRealtimeDatabase:
        """The fake Realtime Database (configurable per test)."""
        self.realtime_database._configured = self.realtime_configured
        return self.realtime_database

    def get_login_approval_setting(self, uid: str) -> Optional[bool]:
        if self.approval_setting_error is not None:
            raise self.approval_setting_error
        return self.approval_setting

    def get_auth_mode_setting(self, uid: str) -> Optional[str]:
        if self.approval_setting_error is not None:
            raise self.approval_setting_error
        return self.auth_mode_setting or (
            "password-approval" if self.approval_setting else "password"
        )

    def get_push_settings(self, uid: str) -> Optional[Dict[str, Any]]:
        if self.push_settings_error is not None:
            raise self.push_settings_error
        return self.push_settings

    def write_notification(
        self,
        target_uid: str,
        notification_type: str,
        from_nick: str = "",
        preview: str = "",
    ) -> str:
        if self.notifications_error is not None:
            raise self.notifications_error
        entry_id = notification_type + "_" + self.local_id
        self.notifications_written.append(
            {
                "targetUid": target_uid,
                "notificationId": entry_id,
                "type": notification_type,
                "fromUid": self.local_id,
                "fromNick": from_nick,
                "preview": preview[:80],
            }
        )
        return entry_id

    def list_notifications(
        self, uid: str, limit: int = 50
    ) -> List[Dict[str, Any]]:
        if self.notifications_error is not None:
            raise self.notifications_error
        return list(self.notifications)[:limit]

    def mark_notification_notified(
        self, uid: str, entry: Dict[str, Any]
    ) -> None:
        self.notifications_marked.append(entry["notificationId"])
        for item in self.notifications:
            if item["notificationId"] == entry["notificationId"]:
                item["notifiedAt"] = "2026-12-14T16:10:00+00:00"

    def list_security_alerts(
        self, uid: str, limit: int = 20
    ) -> List[Dict[str, Any]]:
        return list(self.alert_documents)

    def list_login_approvals(
        self, uid: str, limit: int = 20
    ) -> List[Dict[str, Any]]:
        return list(self.approval_documents)

    def create_security_alert(
        self, uid: str, alert_type: str, device_id: str, device_name: str
    ) -> str:
        if self.security_alert_error is not None:
            raise self.security_alert_error
        self.security_alerts.append(
            {
                "uid": uid,
                "type": alert_type,
                "deviceId": device_id,
                "deviceName": device_name,
            }
        )
        return "alert-1"

    # Per-account language (users/{uid}/settings/preferences):
    # the setting the OS reads at sign-in, the writes it records,
    # and an error that makes reads/writes fail.
    def get_language_setting(self, uid: str) -> Optional[str]:
        if self.language_setting_error is not None:
            raise self.language_setting_error
        return self.language_setting

    def set_language_setting(self, uid: str, language: str) -> None:
        if self.language_setting_error is not None:
            raise self.language_setting_error
        self.language_written.append((uid, language))

    def create_login_approval(
        self,
        uid: str,
        device_id: str,
        device_name: str,
        source: str = "os",
    ) -> str:
        if self.approval_create_error is not None:
            raise self.approval_create_error
        self._created_approval_device = device_id
        self.created_approvals.append(
            {
                "uid": uid,
                "deviceId": device_id,
                "deviceName": device_name,
                "source": source,
            }
        )
        return "request-1"

    def get_login_approval(
        self, uid: str, request_id: str
    ) -> Optional[Dict[str, Any]]:
        device_id = (
            self.approval_device_override
            if self.approval_device_override is not None
            else self._created_approval_device
        )
        return {
            "uid": uid,
            "requestId": request_id,
            "deviceId": device_id,
            "deviceName": "test device",
            "status": self.approval_status,
            "createdAt": "2026-12-11T10:00:00+00:00",
            "decidedAt": "2026-12-11T10:00:30+00:00",
        }

    def delete_login_approval(self, uid: str, request_id: str) -> None:
        self.deleted_approvals.append(request_id)

    def get_punishment(self, uid: str) -> Optional[Dict[str, Any]]:
        if self.punishment_error is not None:
            raise self.punishment_error
        return self.punishments.get(uid)

    def set_punishment(
        self, uid: str, punishment_type: str, reason: str, issued_by: str
    ) -> None:
        self.punishments[uid] = {
            "uid": uid,
            "type": punishment_type,
            "reason": reason,
            "issuedBy": issued_by,
            "issuedAt": "2026-12-11T10:00:00+00:00",
            "active": True,
        }

    def delete_punishment(self, uid: str) -> bool:
        return self.punishments.pop(uid, None) is not None

    def list_punishments(self, limit: int = 20) -> List[Dict[str, Any]]:
        return sorted(
            self.punishments.values(),
            key=lambda record: record["issuedAt"],
            reverse=True,
        )[:limit]

    def list_hack_warnings(self, limit: int = 20) -> List[Dict[str, Any]]:
        return self.hack_warnings[:limit]

    def send_friend_request(self, target_uid: str) -> str:
        friendship_id = self.local_id + "_" + target_uid
        self.friendships[friendship_id] = {
            "friendshipId": friendship_id,
            "userA": self.local_id,
            "userB": target_uid,
            "emailA": self.email,
            "emailB": "",
            "status": "pending",
            "createdAt": "2026-12-11T10:00:00+00:00",
            "decidedAt": None,
        }
        return friendship_id

    def friendship_exists(self, other_uid: str) -> bool:
        return (
            self.local_id + "_" + other_uid in self.friendships
            or other_uid + "_" + self.local_id in self.friendships
        )

    def list_friendships(self, limit: int = 20) -> List[Dict[str, Any]]:
        return sorted(
            self.friendships.values(),
            key=lambda item: item["createdAt"],
            reverse=True,
        )[:limit]

    def accept_friend_request(self, friendship_id: str) -> None:
        record = self.friendships[friendship_id]
        record["status"] = "accepted"
        record["emailB"] = self.email
        record["decidedAt"] = "2026-12-11T11:00:00+00:00"

    def delete_friendship(self, friendship_id: str) -> bool:
        return self.friendships.pop(friendship_id, None) is not None

    # Installed apps: one record per (app, device), keyed by
    # appId_deviceId, as the real client writes them.
    def record_installed_app(
        self, uid: str, app_id: str, device_id: str, device_name: str
    ) -> str:
        record_id = app_id + "_" + device_id
        self.installed_app_records[record_id] = {
            "recordId": record_id,
            "appId": app_id,
            "deviceId": device_id,
            "deviceName": device_name,
            "installedAt": "2026-12-11T10:00:00+00:00",
        }
        return record_id

    def remove_installed_app(
        self, uid: str, app_id: str, device_id: str
    ) -> bool:
        return (
            self.installed_app_records.pop(app_id + "_" + device_id, None)
            is not None
        )

    def list_installed_apps(self, uid: str) -> List[Dict[str, Any]]:
        return sorted(
            self.installed_app_records.values(),
            key=lambda item: item["appId"],
        )

    def list_devices(self, uid: str) -> List[Dict[str, Any]]:
        return [device for device in self.devices if device.get("uid") == uid]

    def revoke_device(self, uid: str, device_id: str) -> None:
        self.revoked_devices.append(device_id)

    def delete_premium(self, uid: str) -> bool:
        if uid in self.premium_deleted:
            return False
        self.premium_deleted.append(uid)
        return True

    def get_premium(self, uid: str) -> Optional[Dict[str, Any]]:
        return getattr(self, "premium_grant", None)

    # Premium tier and profile: the grant the OS reads at sign-in
    # (overridden per test), the verified linked accounts, and the
    # profile documents keyed by UID, with the writes recorded.
    def get_linked_accounts(self, uid: str) -> List[Dict[str, Any]]:
        return list(getattr(self, "linked_accounts", []))

    def get_profile(self, uid: str) -> Optional[Dict[str, Any]]:
        return dict(getattr(self, "profiles", {}).get(uid) or {}) or None

    def set_profile(
        self,
        uid: str,
        display_name: str,
        bio: str,
        accent_key: str,
        tier: str,
        nick: str = "",
        minecraft_name: str = "",
        listed: bool = False,
    ) -> None:
        if not hasattr(self, "profiles"):
            self.profiles = {}
        if not hasattr(self, "profile_written"):
            self.profile_written = []
        self.profiles[uid] = {
            "displayName": display_name,
            "bio": bio,
            "accentColor": accent_key,
            "tier": tier,
            "nick": nick,
            "minecraftName": minecraft_name,
            "listed": listed,
        }
        self.profile_written.append(
            (uid, display_name, bio, accent_key, tier, nick)
        )

    def resolve_nick(self, nick: str) -> Optional[str]:
        return self.nicks.get(nick)

    def claim_nick(self, nick: str) -> bool:
        # Create-only, like the rules: a taken nick is refused.
        if nick in self.nicks:
            return False
        self.nicks[nick] = self.local_id
        return True

    def delete_nick(self, nick: str) -> bool:
        if self.nicks.get(nick) != self.local_id:
            return False
        del self.nicks[nick]
        return True

    def log_access(
        self, uid: str, device_id: str, method: str = "password"
    ) -> None:
        self.access_log_written.append(
            {"uid": uid, "deviceId": device_id, "method": method}
        )

    def list_access_log(
        self, uid: str, limit: int = 20
    ) -> List[Dict[str, Any]]:
        return self.access_log_entries[:limit]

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

    def set_presence(self, uid: str, online: bool) -> None:
        if not hasattr(self, "presence_written"):
            self.presence_written = []
        self.presence_written.append((uid, online))

    def get_presence(self, uid: str):
        return getattr(self, "presences", {}).get(uid)

    def set_directory_entry(
        self, uid, nick, display_name, tier, minecraft_name=""
    ) -> None:
        if not hasattr(self, "directory_written"):
            self.directory_written = []
        self.directory_written.append(
            (uid, nick, display_name, tier, minecraft_name)
        )

    def delete_directory_entry(self, uid: str) -> bool:
        if not hasattr(self, "directory_deleted"):
            self.directory_deleted = []
        self.directory_deleted.append(uid)
        return True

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

    def test_install_records_the_app_on_this_device(self):
        with tempfile.TemporaryDirectory() as directory:
            firebase = FakePendingInstallFirebaseClient()
            firebase.pending_requests = [
                {"appId": "calculator", "status": "pending", "error": ""}
            ]
            store = FakeAppStore()
            app, _output = self._make_app(directory, firebase, store)

            app.process_pending_installs()

            self.assertEqual(store.installed, ["calculator"])
            device_id = app.store.ensure_device_id()
            self.assertIn(
                "calculator_" + device_id, firebase.installed_app_records
            )
            record = firebase.installed_app_records[
                "calculator_" + device_id
            ]
            self.assertEqual(record["appId"], "calculator")
            self.assertEqual(record["deviceId"], device_id)

    def test_targeted_request_for_another_device_is_left_alone(self):
        with tempfile.TemporaryDirectory() as directory:
            firebase = FakePendingInstallFirebaseClient()
            firebase.pending_requests = [
                {
                    "appId": "calculator",
                    "status": "pending",
                    "error": "",
                    "targetDeviceId": "some-other-device",
                }
            ]
            store = FakeAppStore()
            app, _output = self._make_app(directory, firebase, store)

            app.process_pending_installs()

            # Not for this device: nothing installed, and the
            # request stays queued for the target device.
            self.assertEqual(store.installed, [])
            self.assertEqual(firebase.deleted_requests, [])
            self.assertEqual(firebase.failed_requests, [])
            self.assertEqual(firebase.installed_app_records, {})

    def test_targeted_request_for_this_device_is_installed(self):
        with tempfile.TemporaryDirectory() as directory:
            firebase = FakePendingInstallFirebaseClient()
            store = FakeAppStore()
            app, _output = self._make_app(directory, firebase, store)
            own_device_id = app.store.ensure_device_id()
            firebase.pending_requests = [
                {
                    "appId": "calculator",
                    "status": "pending",
                    "error": "",
                    "targetDeviceId": own_device_id,
                }
            ]

            app.process_pending_installs()

            self.assertEqual(store.installed, ["calculator"])
            self.assertEqual(firebase.deleted_requests, ["calculator"])
            self.assertIn(
                "calculator_" + own_device_id,
                firebase.installed_app_records,
            )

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


class AppstoreUninstallTerminalTests(unittest.TestCase):
    def _craft_installed_app(self, directory, app_id="calculator"):
        """A complete installed app under data/apps/store."""
        commit = "c" * 40
        store_root = Path(directory) / "data" / "apps" / "store"
        python_path = (
            store_root / app_id / commit / "venv" / "Scripts" / "python.exe"
            if os.name == "nt"
            else store_root / app_id / commit / "venv" / "bin" / "python"
        )
        python_path.parent.mkdir(parents=True)
        python_path.write_text("test python", encoding="utf-8")
        source = store_root / app_id / commit / "source" / "main.py"
        source.parent.mkdir(parents=True)
        source.write_text("print('calculator')\n", encoding="utf-8")
        (store_root / "installed.json").write_text(
            json.dumps(
                {
                    app_id: {
                        "name": "Calculadora",
                        "version": "1.0",
                        "commit": commit,
                        "entrypoint": "main.py",
                    }
                },
                ensure_ascii=False,
            ),
            encoding="utf-8",
        )

    def _make_app(self, directory, firebase, output, answer="s"):
        app = TerminalApp(
            project_root=Path(directory),
            output_fn=output.append,
            firebase_client=firebase,
            input_fn=lambda _prompt: answer,
        )
        return app

    def _run(self, app, text):
        result = app.engine.execute(text)
        app.perform_action(result, "admin")
        return result

    def test_uninstall_removes_the_app_and_its_record(self):
        with tempfile.TemporaryDirectory() as directory:
            output: List[str] = []
            firebase = FakePendingInstallFirebaseClient()
            app = self._make_app(directory, firebase, output)
            self._craft_installed_app(directory)
            device_id = app.store.ensure_device_id()
            firebase.record_installed_app(
                "firebase-uid-1", "calculator", device_id, "PC (Linux)"
            )
            self.assertIn("calculator", app.app_store.installed_apps())

            self._run(app, "appstore uninstall calculator")

            self.assertNotIn("calculator", app.app_store.installed_apps())
            self.assertFalse(
                (Path(directory) / "data" / "apps" / "store" / "calculator").exists()
            )
            self.assertEqual(firebase.installed_app_records, {})
            self.assertTrue(any("desinstalada" in line for line in output))

    def test_uninstall_cancelled_keeps_the_app(self):
        with tempfile.TemporaryDirectory() as directory:
            output: List[str] = []
            firebase = FakePendingInstallFirebaseClient()
            app = self._make_app(directory, firebase, output, answer="n")
            self._craft_installed_app(directory)

            self._run(app, "appstore uninstall calculator")

            self.assertIn("calculator", app.app_store.installed_apps())
            self.assertTrue(any("cancelada" in line for line in output))

    def test_uninstall_when_not_installed_reports_it(self):
        with tempfile.TemporaryDirectory() as directory:
            output: List[str] = []
            firebase = FakePendingInstallFirebaseClient()
            app = self._make_app(directory, firebase, output)

            self._run(app, "appstore uninstall calculator")

            self.assertTrue(
                any("ainda não está instalada" in line for line in output)
            )


class ImmediateRevocationTests(unittest.TestCase):
    """Feature 1: a revocation ends a running session, not just the next login."""

    def _make_app(self, directory, firebase, output):
        app = TerminalApp(
            project_root=Path(directory),
            input_fn=lambda _prompt: "logout",
            output_fn=output.append,
            firebase_client=firebase,
        )
        app.current_user_id = "firebase-uid-1"
        app.current_user_email = "cloud@example.com"
        # Pretend the session started long ago, so a check is due.
        app._monotonic = lambda: 1000.0
        app._last_revocation_check = 0.0
        return app

    def test_revoked_device_ends_running_session_at_next_check(self):
        with tempfile.TemporaryDirectory() as directory:
            output: List[str] = []
            firebase = FakeFirebaseClient()
            firebase.device_record = {"revoked": True, "activated": True}
            app = self._make_app(directory, firebase, output)

            self.assertTrue(app.maybe_check_revocation())
            self.assertTrue(app.session_revoked)

            # The session loop logs out and returns to the login screen.
            self.assertFalse(app._session("test-user"))
            self.assertTrue(firebase.logged_out)
            self.assertTrue(
                any("revogado" in line for line in output),
                output,
            )

    def test_unreachable_server_keeps_session(self):
        with tempfile.TemporaryDirectory() as directory:
            output: List[str] = []

            class UnreachableClient(FakeFirebaseClient):
                def get_device(self, uid, device_id):
                    raise FirebaseError("Firebase: indisponível.")

            firebase = UnreachableClient()
            app = self._make_app(directory, firebase, output)

            self.assertFalse(app.maybe_check_revocation())
            self.assertFalse(app.session_revoked)
            # The session continues normally (logout is the typed command).
            self.assertTrue(app._session("test-user"))

    def test_revocation_check_is_throttled_to_five_minutes(self):
        with tempfile.TemporaryDirectory() as directory:
            output: List[str] = []
            calls: List[str] = []

            class CountingClient(FakeFirebaseClient):
                def get_device(self, uid, device_id):
                    calls.append(device_id)
                    return {"revoked": False, "activated": True}

            firebase = CountingClient()
            app = self._make_app(directory, firebase, output)

            self.assertFalse(app.maybe_check_revocation())
            self.assertFalse(app.maybe_check_revocation())
            self.assertEqual(len(calls), 1)

            # Forcing the check (e.g. a cloud sync) always runs it.
            self.assertFalse(app.maybe_check_revocation(force=True))
            self.assertEqual(len(calls), 2)

    def test_cloud_restore_rechecks_revocation(self):
        with tempfile.TemporaryDirectory() as directory:
            output: List[str] = []
            firebase = FakeFirebaseClient()
            firebase.device_record = {"revoked": True, "activated": True}
            firebase.snapshot_to_download = {"version": 1, "history": [], "note": ""}
            app = self._make_app(directory, firebase, output)

            app._cloud_restore("test-user")

            self.assertTrue(app.session_revoked)
            self.assertTrue(
                any("restaurados do Firestore" in line for line in output),
                output,
            )

    def test_session_revoked_flag_clears_on_logout(self):
        with tempfile.TemporaryDirectory() as directory:
            output: List[str] = []
            firebase = FakeFirebaseClient()
            firebase.device_record = {"revoked": True, "activated": True}
            app = self._make_app(directory, firebase, output)

            self.assertTrue(app.maybe_check_revocation())
            app.firebase_logout()
            self.assertFalse(app.session_revoked)


class AccessLogTests(unittest.TestCase):
    """Feature 2: successful sign-ins go to Firestore; failures stay local."""

    def test_successful_login_writes_one_access_log_entry(self):
        with tempfile.TemporaryDirectory() as directory:
            output: List[str] = []
            firebase = FakeFirebaseClient()
            firebase.device_record = {"activated": True, "revoked": False}
            inputs = iter(["1", "cloud@example.com"])
            app = TerminalApp(
                project_root=Path(directory),
                input_fn=lambda _prompt: next(inputs),
                password_fn=lambda _prompt: "correct-horse-123",
                output_fn=output.append,
                firebase_client=firebase,
            )
            app.store.create_account("miguel", "correct-horse")

            self.assertEqual(app._login(), "firebase-uid-1")
            self.assertEqual(len(firebase.access_log_written), 1)
            entry = firebase.access_log_written[0]
            self.assertEqual(entry["uid"], "firebase-uid-1")
            self.assertEqual(entry["deviceId"], app.store.ensure_device_id())
            self.assertEqual(entry["method"], "password")
            self.assertEqual(app.store.list_failed_logins(), [])

    def test_failed_logins_land_in_the_local_log_only(self):
        with tempfile.TemporaryDirectory() as directory:
            firebase = FakeFailingFirebaseClient()
            inputs = iter(["1", "a@example.com"] * 5)
            app = TerminalApp(
                project_root=Path(directory),
                input_fn=lambda _prompt: next(inputs),
                password_fn=lambda _prompt: "wrong-password-123",
                output_fn=lambda _message: None,
                firebase_client=firebase,
            )
            app.store.create_account("miguel", "correct-horse")

            self.assertIsNone(app._login())
            self.assertEqual(firebase.access_log_written, [])
            failures = app.store.list_failed_logins()
            self.assertEqual(len(failures), 5)
            # Newest first: the fifth failure is the lockout.
            self.assertEqual(failures[0][1], "locked_out")
            self.assertTrue(all(item[1] == "wrong_password" for item in failures[1:]))
            self.assertTrue(all(item[0] == "a@example.com" for item in failures))
            # No password is ever recorded.
            self.assertNotIn(
                "wrong-password-123", "\n".join(item[0] for item in failures)
            )

    def test_network_failure_is_recorded_as_network(self):
        with tempfile.TemporaryDirectory() as directory:

            class UnreachableClient(FakeFirebaseClient):
                def login(self, email: str, password: str) -> None:
                    raise FirebaseError("Falha de ligação ao Firebase: sem rede.")

            firebase = UnreachableClient()
            inputs = iter(["1", "net@example.com"] * 5)
            app = TerminalApp(
                project_root=Path(directory),
                input_fn=lambda _prompt: next(inputs),
                password_fn=lambda _prompt: "correct-horse-123",
                output_fn=lambda _message: None,
                firebase_client=firebase,
            )
            app.store.create_account("miguel", "correct-horse")

            self.assertIsNone(app._login())
            failures = app.store.list_failed_logins()
            self.assertEqual(len(failures), 5)
            self.assertEqual(failures[0][1], "locked_out")
            self.assertTrue(all(item[1] == "network" for item in failures[1:]))

    def test_non_admin_cannot_use_accesslog(self):
        from caoatrevido_os.commands import CommandEngine

        engine = CommandEngine(is_admin=lambda: False)
        result = engine.execute("accesslog")
        self.assertIsNone(result.action)
        self.assertIn("só para o administrador", result.output)
        self.assertNotIn("accesslog", engine._descriptions())

    def test_admin_accesslog_lists_local_failures(self):
        from caoatrevido_os.admin import ADMIN_UID
        from caoatrevido_os.commands import CommandEngine, CommandResult

        with tempfile.TemporaryDirectory() as directory:
            output: List[str] = []
            firebase = FakeFirebaseClient()
            firebase.local_id = ADMIN_UID
            app = TerminalApp(
                project_root=Path(directory),
                input_fn=lambda _prompt: "logout",
                output_fn=output.append,
                firebase_client=firebase,
            )
            app.current_user_id = ADMIN_UID
            app.store.record_failed_login("a@example.com", "wrong_password")

            engine = CommandEngine(is_admin=app._is_admin_uid)
            result = engine.execute("accesslog")
            self.assertEqual(result.action, "accesslog")
            app.perform_action(CommandResult("", action="accesslog"), "miguel")
            self.assertTrue(
                any("a@example.com" in line for line in output), output
            )
            self.assertTrue(
                any("palavra-passe errada" in line for line in output), output
            )

    def test_admin_accesslog_uid_reads_firestore_log(self):
        from caoatrevido_os.admin import ADMIN_UID
        from caoatrevido_os.commands import CommandEngine

        with tempfile.TemporaryDirectory() as directory:
            output: List[str] = []
            firebase = FakeFirebaseClient()
            firebase.local_id = ADMIN_UID
            firebase.access_log_entries = [
                {
                    "uid": "other-uid",
                    "entryId": "entry-1",
                    "deviceId": "device-abcdef",
                    "method": "password",
                    "result": "ok",
                    "createdAt": "2026-12-11T10:00:00+00:00",
                }
            ]
            app = TerminalApp(
                project_root=Path(directory),
                input_fn=lambda _prompt: "logout",
                output_fn=output.append,
                firebase_client=firebase,
            )
            app.current_user_id = ADMIN_UID

            engine = CommandEngine(is_admin=app._is_admin_uid)
            result = engine.execute("admin accesslog other-uid")
            self.assertEqual(result.action, "admin:accesslog:other-uid")
            app._handle_admin_action("admin:accesslog:other-uid")
            self.assertTrue(
                any("device-abcde" in line for line in output), output
            )
            self.assertTrue(
                any("2026-12-11 10:00" in line for line in output), output
            )


class AutoLockTests(unittest.TestCase):
    """Feature 3: the session locks after inactivity, local password only."""

    def _make_app(self, directory, inputs, passwords, output):
        app = TerminalApp(
            project_root=Path(directory),
            input_fn=lambda _prompt: next(inputs),
            password_fn=lambda _prompt: next(passwords),
            output_fn=output.append,
        )
        app.store.create_account("miguel", "correct-horse")
        return app

    def test_auto_lock_triggers_after_timeout_and_unlocks(self):
        with tempfile.TemporaryDirectory() as directory:
            output: List[str] = []
            clock = [0.0]
            # "help" at minute 0, then an empty read that lets 16
            # idle minutes pass, then "logout".
            inputs = iter(["help", "", "logout"])
            app = self._make_app(
                directory,
                inputs,
                iter(["correct-horse"]),
                output,
            )
            app._monotonic = lambda: clock[0]
            original_input = app.input_fn

            def advancing_input(prompt):
                value = original_input(prompt)
                if value == "":
                    clock[0] = 16 * 60
                return value

            app.input_fn = advancing_input

            self.assertTrue(app._session("firebase-uid-1"))
            self.assertTrue(any("bloqueada" in line for line in output), output)
            self.assertTrue(
                any("desbloqueada" in line for line in output), output
            )

    def test_wrong_local_password_does_not_unlock(self):
        with tempfile.TemporaryDirectory() as directory:
            output: List[str] = []
            clock = [0.0]
            inputs = iter(["help", "", "logout"])
            app = self._make_app(
                directory,
                inputs,
                iter(["wrong-password", "correct-horse"]),
                output,
            )
            app._monotonic = lambda: clock[0]
            original_input = app.input_fn

            def advancing_input(prompt):
                value = original_input(prompt)
                if value == "":
                    clock[0] = 16 * 60
                return value

            app.input_fn = advancing_input

            self.assertTrue(app._session("firebase-uid-1"))
            self.assertTrue(any("incorreta" in line for line in output), output)
            self.assertTrue(
                any("desbloqueada" in line for line in output), output
            )

    def test_lock_command_locks_immediately(self):
        with tempfile.TemporaryDirectory() as directory:
            output: List[str] = []
            app = self._make_app(
                directory,
                iter(["lock", "logout"]),
                iter(["correct-horse"]),
                output,
            )
            self.assertTrue(app._session("firebase-uid-1"))
            self.assertTrue(any("bloqueada" in line for line in output), output)

    def test_lock_timeout_command_changes_the_timeout(self):
        from caoatrevido_os.commands import CommandEngine, CommandResult

        with tempfile.TemporaryDirectory() as directory:
            output: List[str] = []
            app = TerminalApp(
                project_root=Path(directory),
                input_fn=lambda _prompt: "logout",
                output_fn=output.append,
            )
            app.store.create_account("miguel", "correct-horse")
            app._local_username = "miguel"
            app._in_session = True
            engine = CommandEngine()

            self.assertEqual(app.lock_timeout_minutes, 15)
            result = engine.execute("lock timeout 30")
            self.assertEqual(result.action, "lock:timeout:30")
            app.perform_action(CommandResult("", action="lock:timeout:30"), "miguel")
            self.assertEqual(app.lock_timeout_minutes, 30)
            # The setting survives a new TerminalApp on the same store.
            again = TerminalApp(
                project_root=Path(directory),
                output_fn=lambda _message: None,
            )
            self.assertEqual(again.lock_timeout_minutes, 30)

            result = engine.execute("lock timeout 0")
            app.perform_action(CommandResult("", action="lock:timeout:0"), "miguel")
            self.assertEqual(app.lock_timeout_minutes, 0)
            app._monotonic = lambda: 10_000.0
            self.assertFalse(app.auto_lock_due())

            result = engine.execute("lock timeout 999")
            self.assertIsNone(result.action)
            self.assertIn("Uso: lock timeout", result.output)
            self.assertEqual(app.lock_timeout_minutes, 0)

    def test_busy_operation_pauses_the_timer(self):
        with tempfile.TemporaryDirectory() as directory:
            clock = [0.0]
            app = TerminalApp(
                project_root=Path(directory),
                output_fn=lambda _message: None,
            )
            app.store.create_account("miguel", "correct-horse")
            app._monotonic = lambda: clock[0]
            app._local_username = "miguel"
            app._in_session = True
            app.note_activity()
            clock[0] = 16 * 60
            self.assertTrue(app.auto_lock_due())
            with app._busy():
                self.assertFalse(app.auto_lock_due())
            self.assertEqual(app._busy_count, 0)
            self.assertTrue(app.auto_lock_due())

    def test_no_lock_without_a_local_account(self):
        with tempfile.TemporaryDirectory() as directory:
            output: List[str] = []

            def never_password(_prompt):
                raise AssertionError("unlock must never be attempted")

            app = TerminalApp(
                project_root=Path(directory),
                input_fn=lambda _prompt: "logout",
                password_fn=never_password,
                output_fn=output.append,
            )
            app._monotonic = lambda: 10_000.0
            self.assertTrue(app._session("test-user"))
            self.assertFalse(any("bloqueada" in line for line in output))

    def test_lock_is_allowed_in_safety_mode(self):
        from caoatrevido_os.commands import CommandEngine

        engine = CommandEngine()
        result = engine.execute("lock", safe_mode=True)
        self.assertEqual(result.action, "lock")


class LoginApprovalTests(unittest.TestCase):
    """Feature 4: login approval via the site (no TOTP anywhere)."""

    def _make_app(self, directory, firebase, output):
        inputs = iter(["1", "cloud@example.com"])
        app = TerminalApp(
            project_root=Path(directory),
            input_fn=lambda _prompt: next(inputs),
            password_fn=lambda _prompt: "correct-horse-123",
            output_fn=output.append,
            firebase_client=firebase,
        )
        app.store.create_account("miguel", "correct-horse")
        app._approval_poll_seconds = 0
        app._approval_timeout_seconds = 0.05
        return app

    def test_2fa_off_login_proceeds_unchanged(self):
        with tempfile.TemporaryDirectory() as directory:
            output: List[str] = []
            firebase = FakeFirebaseClient()
            firebase.device_record = {"activated": True, "revoked": False}
            firebase.approval_setting = None
            app = self._make_app(directory, firebase, output)

            self.assertEqual(app._login(), "firebase-uid-1")
            self.assertEqual(firebase.created_approvals, [])
            self.assertEqual(len(firebase.access_log_written), 1)
            self.assertEqual(
                firebase.access_log_written[0]["method"], "password"
            )

    def test_2fa_on_approved_login_proceeds(self):
        with tempfile.TemporaryDirectory() as directory:
            output: List[str] = []
            firebase = FakeFirebaseClient()
            firebase.device_record = {"activated": True, "revoked": False}
            firebase.approval_setting = True
            firebase.approval_status = "approved"
            app = self._make_app(directory, firebase, output)

            self.assertEqual(app._login(), "firebase-uid-1")
            self.assertEqual(len(firebase.created_approvals), 1)
            request = firebase.created_approvals[0]
            self.assertEqual(request["uid"], "firebase-uid-1")
            self.assertEqual(request["deviceId"], app.store.ensure_device_id())
            self.assertTrue(request["deviceName"])
            self.assertEqual(len(firebase.access_log_written), 1)
            self.assertEqual(
                firebase.access_log_written[0]["method"], "password+approval"
            )
            self.assertTrue(
                any("aprovação" in line for line in output), output
            )

    def test_2fa_on_denied_login_is_refused(self):
        with tempfile.TemporaryDirectory() as directory:
            output: List[str] = []
            firebase = FakeFirebaseClient()
            firebase.device_record = {"activated": True, "revoked": False}
            firebase.approval_setting = True
            firebase.approval_status = "denied"
            app = self._make_app(directory, firebase, output)

            self.assertIsNone(app._login())
            self.assertTrue(firebase.logged_out)
            self.assertEqual(firebase.access_log_written, [])
            failures = app.store.list_failed_logins()
            self.assertEqual(len(failures), 1)
            self.assertEqual(failures[0][1], "approval_denied")
            # A denial never counts towards the 5-login lockout:
            # the password was right.
            self.assertEqual(app._failed_firebase_logins, 0)
            self.assertTrue(any("recusado" in line for line in output), output)

    def test_2fa_on_timeout_deletes_the_request_and_refuses(self):
        with tempfile.TemporaryDirectory() as directory:
            output: List[str] = []
            firebase = FakeFirebaseClient()
            firebase.device_record = {"activated": True, "revoked": False}
            firebase.approval_setting = True
            firebase.approval_status = "pending"
            app = self._make_app(directory, firebase, output)

            self.assertIsNone(app._login())
            self.assertTrue(firebase.logged_out)
            self.assertEqual(firebase.deleted_approvals, ["request-1"])
            failures = app.store.list_failed_logins()
            self.assertEqual(len(failures), 1)
            self.assertEqual(failures[0][1], "approval_expired")
            self.assertEqual(app._failed_firebase_logins, 0)

    def test_decision_for_another_device_is_ignored(self):
        with tempfile.TemporaryDirectory() as directory:
            output: List[str] = []
            firebase = FakeFirebaseClient()
            firebase.device_record = {"activated": True, "revoked": False}
            firebase.approval_setting = True
            firebase.approval_status = "approved"
            firebase.approval_device_override = "some-other-device"
            app = self._make_app(directory, firebase, output)

            self.assertIsNone(app._login())
            self.assertTrue(firebase.logged_out)
            self.assertEqual(firebase.access_log_written, [])

    def test_unreadable_setting_proceeds_with_a_warning(self):
        with tempfile.TemporaryDirectory() as directory:
            output: List[str] = []
            firebase = FakeFirebaseClient()
            firebase.device_record = {"activated": True, "revoked": False}
            firebase.approval_setting_error = FirebaseError(
                "HTTP 403: Firestore recusou o pedido."
            )
            app = self._make_app(directory, firebase, output)

            self.assertEqual(app._login(), "firebase-uid-1")
            self.assertEqual(firebase.created_approvals, [])
            self.assertTrue(any("Aviso" in line for line in output), output)

    def test_request_creation_failure_fails_closed(self):
        with tempfile.TemporaryDirectory() as directory:
            output: List[str] = []
            firebase = FakeFirebaseClient()
            firebase.device_record = {"activated": True, "revoked": False}
            firebase.approval_setting = True
            firebase.approval_create_error = FirebaseError(
                "HTTP 403: Firestore recusou o pedido."
            )
            app = self._make_app(directory, firebase, output)

            self.assertIsNone(app._login())
            self.assertTrue(firebase.logged_out)
            self.assertEqual(firebase.access_log_written, [])


    def test_approval_only_trusted_device_skips_approval_wait(self):
        with tempfile.TemporaryDirectory() as directory:
            output: List[str] = []
            firebase = FakeFirebaseClient()
            firebase.device_record = {
                "activated": True,
                "revoked": False,
                "trusted": True,
            }
            firebase.auth_mode_setting = "approval-only"
            app = self._make_app(directory, firebase, output)
            self.assertEqual(app._login(), "firebase-uid-1")
            self.assertEqual(firebase.created_approvals, [])
            self.assertEqual(app._auth_mode, "approval-only")
            self.assertTrue(app._device_trusted)

    def test_approval_only_untrusted_device_still_waits(self):
        with tempfile.TemporaryDirectory() as directory:
            output: List[str] = []
            firebase = FakeFirebaseClient()
            firebase.device_record = {
                "activated": True,
                "revoked": False,
                "trusted": False,
            }
            firebase.auth_mode_setting = "approval-only"
            firebase.approval_status = "approved"
            app = self._make_app(directory, firebase, output)
            self.assertEqual(app._login(), "firebase-uid-1")
            self.assertEqual(len(firebase.created_approvals), 1)
            self.assertEqual(
                firebase.access_log_written[0]["method"],
                "password+approval",
            )

    def test_approval_only_lock_approved_without_local_password(self):
        with tempfile.TemporaryDirectory() as directory:
            output: List[str] = []
            firebase = FakeFirebaseClient()
            firebase.device_record = {
                "activated": True,
                "revoked": False,
                "trusted": True,
            }
            firebase.auth_mode_setting = "approval-only"
            firebase.approval_status = "approved"
            app = self._make_app(directory, firebase, output)
            self.assertEqual(app._login(), "firebase-uid-1")
            app.current_user_id = "firebase-uid-1"
            app._local_username = "miguel"
            app.password_fn = lambda _prompt: (_ for _ in ()).throw(
                AssertionError("local password must not be asked")
            )
            app._lock_session()
            self.assertFalse(app._locked)
            self.assertEqual(
                firebase.created_approvals[-1]["source"], "unlock"
            )
            self.assertTrue(
                any("desbloqueada por aprovação" in line for line in output),
                output,
            )

    def test_approval_only_lock_denied_falls_back_to_local_password(self):
        with tempfile.TemporaryDirectory() as directory:
            output: List[str] = []
            firebase = FakeFirebaseClient()
            firebase.device_record = {
                "activated": True,
                "revoked": False,
                "trusted": True,
            }
            firebase.auth_mode_setting = "approval-only"
            firebase.approval_status = "denied"
            app = self._make_app(directory, firebase, output)
            self.assertEqual(app._login(), "firebase-uid-1")
            app.current_user_id = "firebase-uid-1"
            app._local_username = "miguel"
            passwords = iter(["correct-horse"])
            app.password_fn = lambda _prompt: next(passwords)
            app._lock_session()
            self.assertFalse(app._locked)
            self.assertTrue(
                any("não desbloqueou" in line for line in output), output
            )


class PushNotificationTests(unittest.TestCase):
    """Push to the phone's notification centre + revoked alerts.

    The OS sends the Web Push itself (webpush.py) when it creates
    a login-approval request or spots a revoked device. Sending
    is patched out here — the crypto/HTTP layer has its own
    tests in test_webpush.py — and every failure must stay
    best-effort: login, approval and refusal never depend on it.
    """

    PUSH_SETTINGS = {
        "endpoint": "https://push.example.com/subscription-1",
        "p256dh": "p256dh",
        "auth": "auth",
        "vapidPublicKey": "public",
        "vapidPrivateKey": "private",
        "enabled": True,
    }

    def _make_app(self, directory, firebase, output):
        inputs = iter(["1", "cloud@example.com"])
        app = TerminalApp(
            project_root=Path(directory),
            input_fn=lambda _prompt: next(inputs),
            password_fn=lambda _prompt: "correct-horse-123",
            output_fn=output.append,
            firebase_client=firebase,
        )
        app.store.create_account("miguel", "correct-horse")
        app._approval_poll_seconds = 0
        app._approval_timeout_seconds = 0.05
        return app

    def test_approval_request_pushes_to_the_phone(self):
        with tempfile.TemporaryDirectory() as directory:
            output: List[str] = []
            firebase = FakeFirebaseClient()
            firebase.device_record = {"activated": True, "revoked": False}
            firebase.approval_setting = True
            firebase.approval_status = "approved"
            firebase.push_settings = dict(self.PUSH_SETTINGS)
            app = self._make_app(directory, firebase, output)

            with patch(
                "caoatrevido_os.webpush.send_web_push", return_value=201
            ) as send:
                self.assertEqual(app._login(), "firebase-uid-1")

            send.assert_called_once()
            settings, payload = send.call_args[0]
            self.assertEqual(settings["endpoint"], self.PUSH_SETTINGS["endpoint"])
            self.assertIn("Pedido de login", payload["title"])
            self.assertEqual(payload["tag"], "login-approval-request-1")
            self.assertEqual(payload["url"], "./#shield")

    def test_push_failure_never_blocks_an_approved_login(self):
        with tempfile.TemporaryDirectory() as directory:
            output: List[str] = []
            firebase = FakeFirebaseClient()
            firebase.device_record = {"activated": True, "revoked": False}
            firebase.approval_setting = True
            firebase.approval_status = "approved"
            firebase.push_settings = dict(self.PUSH_SETTINGS)
            app = self._make_app(directory, firebase, output)

            with patch(
                "caoatrevido_os.webpush.send_web_push",
                side_effect=RuntimeError("push service down"),
            ):
                self.assertEqual(app._login(), "firebase-uid-1")

    def test_no_push_settings_means_no_push(self):
        with tempfile.TemporaryDirectory() as directory:
            output: List[str] = []
            firebase = FakeFirebaseClient()
            firebase.device_record = {"activated": True, "revoked": False}
            firebase.approval_setting = True
            firebase.approval_status = "approved"
            firebase.push_settings = None
            app = self._make_app(directory, firebase, output)

            with patch("caoatrevido_os.webpush.send_web_push") as send:
                self.assertEqual(app._login(), "firebase-uid-1")
            send.assert_not_called()

    def test_revoked_device_login_writes_alert_and_pushes(self):
        with tempfile.TemporaryDirectory() as directory:
            output: List[str] = []
            firebase = FakeFirebaseClient()
            firebase.device_record = {"activated": True, "revoked": True}
            firebase.push_settings = dict(self.PUSH_SETTINGS)
            app = self._make_app(directory, firebase, output)

            with patch(
                "caoatrevido_os.webpush.send_web_push", return_value=201
            ) as send:
                self.assertIsNone(app._login())

            self.assertTrue(firebase.logged_out)
            self.assertEqual(len(firebase.security_alerts), 1)
            alert = firebase.security_alerts[0]
            self.assertEqual(alert["type"], "revoked_device_login")
            self.assertEqual(alert["uid"], "firebase-uid-1")
            self.assertEqual(
                alert["deviceId"], app.store.ensure_device_id()
            )
            self.assertTrue(alert["deviceName"])
            send.assert_called_once()
            payload = send.call_args[0][1]
            self.assertIn("dispositivo revogado", payload["title"])
            self.assertTrue(payload["tag"].startswith("revoked-device-"))

    def test_alert_and_push_failures_never_block_the_refusal(self):
        with tempfile.TemporaryDirectory() as directory:
            output: List[str] = []
            firebase = FakeFirebaseClient()
            firebase.device_record = {"activated": True, "revoked": True}
            firebase.push_settings = dict(self.PUSH_SETTINGS)
            firebase.security_alert_error = FirebaseError(
                "HTTP 403: Firestore recusou o pedido."
            )
            app = self._make_app(directory, firebase, output)

            with patch(
                "caoatrevido_os.webpush.send_web_push",
                side_effect=RuntimeError("push service down"),
            ):
                self.assertIsNone(app._login())
            self.assertTrue(firebase.logged_out)

    def test_mid_session_revocation_alerts_once(self):
        with tempfile.TemporaryDirectory() as directory:
            output: List[str] = []
            firebase = FakeFirebaseClient()
            firebase.device_record = {"revoked": True, "activated": True}
            firebase.push_settings = dict(self.PUSH_SETTINGS)
            app = TerminalApp(
                project_root=Path(directory),
                input_fn=lambda _prompt: "logout",
                output_fn=output.append,
                firebase_client=firebase,
            )
            app.current_user_id = "firebase-uid-1"
            app.current_user_email = "cloud@example.com"
            app._monotonic = lambda: 1000.0
            app._last_revocation_check = 0.0

            with patch(
                "caoatrevido_os.webpush.send_web_push", return_value=201
            ) as send:
                self.assertTrue(app.maybe_check_revocation())
                # Repeated checks never alert twice.
                self.assertTrue(app.maybe_check_revocation(force=True))

            self.assertEqual(len(firebase.security_alerts), 1)
            self.assertEqual(
                firebase.security_alerts[0]["type"],
                "revoked_device_session_ended",
            )
            send.assert_called_once()
            payload = send.call_args[0][1]
            self.assertIn("Sessão terminada", payload["title"])


class FriendNotificationTests(unittest.TestCase):
    """Friend-request / DM inbox: senders leave entries, the
    recipient's running OS rings the phone and marks them rung.
    """

    PUSH_SETTINGS = PushNotificationTests.PUSH_SETTINGS

    def _signed_in_app(self, directory, firebase, output):
        app = TerminalApp(
            project_root=Path(directory),
            input_fn=lambda _prompt: "logout",
            output_fn=output.append,
            firebase_client=firebase,
        )
        app.current_user_id = "firebase-uid-1"
        app.current_user_email = "cloud@example.com"
        app.profile = {"nick": "miguel"}
        app._monotonic = lambda: 1000.0
        app._last_notification_check = 0.0
        return app

    @staticmethod
    def _entry(entry_id, entry_type, **overrides):
        entry = {
            "uid": "firebase-uid-1",
            "notificationId": entry_id,
            "type": entry_type,
            "fromUid": "guest-uid-2",
            "fromNick": "maria",
            "preview": "Olá!" if entry_type == "message" else "",
            "createdAt": "2026-12-14T16:09:00+00:00",
            "notifiedAt": None,
        }
        entry.update(overrides)
        return entry

    def test_poll_pushes_new_entries_once_and_marks_them(self):
        with tempfile.TemporaryDirectory() as directory:
            output: List[str] = []
            firebase = FakeFirebaseClient()
            firebase.push_settings = dict(self.PUSH_SETTINGS)
            # Newest first, as list_notifications returns them.
            firebase.notifications = [
                self._entry(
                    "message_guest-uid-2",
                    "message",
                    createdAt="2026-12-14T16:09:30+00:00",
                ),
                self._entry("friend_request_guest-uid-2", "friend_request"),
            ]
            app = self._signed_in_app(directory, firebase, output)

            with patch(
                "caoatrevido_os.webpush.send_web_push", return_value=201
            ) as send:
                self.assertEqual(
                    app.maybe_check_notifications(force=True), 2
                )
                # Already rung (notifiedAt set): never again.
                self.assertEqual(
                    app.maybe_check_notifications(force=True), 0
                )

            self.assertEqual(send.call_count, 2)
            payloads = [call[0][1] for call in send.call_args_list]
            # Oldest first: the friend request rings before the DM.
            self.assertIn("Pedido de amizade — @maria", payloads[0]["title"])
            self.assertEqual(payloads[0]["url"], "./#amigos")
            self.assertIn("Mensagem de @maria", payloads[1]["title"])
            self.assertEqual(payloads[1]["body"], "Olá!")
            self.assertEqual(payloads[1]["url"], "./#mensagens")
            self.assertEqual(
                firebase.notifications_marked,
                ["friend_request_guest-uid-2", "message_guest-uid-2"],
            )

    def test_already_notified_entry_is_skipped(self):
        with tempfile.TemporaryDirectory() as directory:
            output: List[str] = []
            firebase = FakeFirebaseClient()
            firebase.push_settings = dict(self.PUSH_SETTINGS)
            firebase.notifications = [
                self._entry(
                    "message_guest-uid-2",
                    "message",
                    notifiedAt="2026-12-14T16:09:40+00:00",
                )
            ]
            app = self._signed_in_app(directory, firebase, output)

            with patch("caoatrevido_os.webpush.send_web_push") as send:
                self.assertEqual(
                    app.maybe_check_notifications(force=True), 0
                )
            send.assert_not_called()
            self.assertEqual(firebase.notifications_marked, [])

    def test_push_failure_does_not_crash_or_mark(self):
        with tempfile.TemporaryDirectory() as directory:
            output: List[str] = []
            firebase = FakeFirebaseClient()
            firebase.push_settings = dict(self.PUSH_SETTINGS)
            firebase.notifications = [
                self._entry("message_guest-uid-2", "message")
            ]
            app = self._signed_in_app(directory, firebase, output)

            with patch(
                "caoatrevido_os.webpush.send_web_push",
                side_effect=RuntimeError("push service down"),
            ):
                self.assertEqual(
                    app.maybe_check_notifications(force=True), 0
                )
            self.assertEqual(firebase.notifications_marked, [])
            # The next poll retries and rings.
            with patch(
                "caoatrevido_os.webpush.send_web_push", return_value=201
            ) as send:
                self.assertEqual(
                    app.maybe_check_notifications(force=True), 1
                )
            send.assert_called_once()
            self.assertEqual(
                firebase.notifications_marked, ["message_guest-uid-2"]
            )

    def test_poll_pauses_in_safety_mode_and_while_locked(self):
        with tempfile.TemporaryDirectory() as directory:
            output: List[str] = []
            firebase = FakeFirebaseClient()
            firebase.push_settings = dict(self.PUSH_SETTINGS)
            firebase.notifications = [
                self._entry("message_guest-uid-2", "message")
            ]
            app = self._signed_in_app(directory, firebase, output)

            with patch("caoatrevido_os.webpush.send_web_push") as send:
                app.safe_mode = True
                self.assertEqual(
                    app.maybe_check_notifications(force=True), 0
                )
                app.safe_mode = False
                app._locked = True
                self.assertEqual(
                    app.maybe_check_notifications(force=True), 0
                )
            send.assert_not_called()

    def test_friends_add_leaves_a_notification(self):
        with tempfile.TemporaryDirectory() as directory:
            output: List[str] = []
            firebase = FakeFirebaseClient()
            app = self._signed_in_app(directory, firebase, output)

            app._friends_add(firebase, "guest-uid-2")

            self.assertEqual(len(firebase.notifications_written), 1)
            written = firebase.notifications_written[0]
            self.assertEqual(written["targetUid"], "guest-uid-2")
            self.assertEqual(
                written["notificationId"],
                "friend_request_firebase-uid-1",
            )
            self.assertEqual(written["fromNick"], "miguel")
            self.assertEqual(written["preview"], "")

    def test_dm_leaves_a_capped_preview_notification(self):
        with tempfile.TemporaryDirectory() as directory:
            output: List[str] = []
            firebase = FakeFirebaseClient()
            firebase.friendships["firebase-uid-1_guest-uid-2"] = {
                "friendshipId": "firebase-uid-1_guest-uid-2",
                "userA": "firebase-uid-1",
                "userB": "guest-uid-2",
                "emailA": "cloud@example.com",
                "emailB": "maria@example.com",
                "status": "accepted",
                "createdAt": "2026-12-11T10:00:00+00:00",
                "decidedAt": None,
            }
            app = self._signed_in_app(directory, firebase, output)

            app._chat_send_dm(
                firebase.realtime(), "guest-uid-2", "x" * 200
            )

            self.assertEqual(len(firebase.notifications_written), 1)
            written = firebase.notifications_written[0]
            self.assertEqual(written["type"], "message")
            self.assertEqual(len(written["preview"]), 80)

    def test_notification_write_failure_never_blocks_the_action(self):
        with tempfile.TemporaryDirectory() as directory:
            output: List[str] = []
            firebase = FakeFirebaseClient()
            firebase.notifications_error = FirebaseError(
                "HTTP 403: Firestore recusou o pedido."
            )
            app = self._signed_in_app(directory, firebase, output)

            # The request is sent; only the notification is missing.
            app._friends_add(firebase, "guest-uid-2")
            self.assertIn(
                "firebase-uid-1_guest-uid-2", firebase.friendships
            )

    def test_dm_direct_push_marks_notified_request_does_not(self):
        # Direct friend push: a DM rings the friend's phone
        # straight away (accepted-friend read of settings/push)
        # and marks the inbox entry notified; a friend request
        # never direct-pushes (not friends yet).
        with tempfile.TemporaryDirectory() as directory:
            output: List[str] = []
            firebase = FakeFirebaseClient()
            firebase.push_settings = dict(
                PushNotificationTests.PUSH_SETTINGS
            )
            app = self._signed_in_app(directory, firebase, output)

            with patch(
                "caoatrevido_os.webpush.send_web_push",
                return_value=201,
            ) as send:
                app._leave_notification(
                    firebase, "guest-uid-2", "message", "olá"
                )
            send.assert_called_once()
            payload = send.call_args[0][1]
            self.assertEqual(payload["title"], "Mensagem de @miguel")
            self.assertEqual(payload["body"], "olá")
            self.assertEqual(
                payload["tag"],
                "notification-message_firebase-uid-1",
            )
            self.assertEqual(
                firebase.notifications_marked,
                ["message_firebase-uid-1"],
            )

            with patch(
                "caoatrevido_os.webpush.send_web_push",
                return_value=201,
            ) as send:
                app._leave_notification(
                    firebase, "guest-uid-2", "friend_request"
                )
            send.assert_not_called()
            self.assertEqual(len(firebase.notifications_written), 2)

            # A refused push (e.g. friendPush off / rules deny
            # the read) never raises: inbox + poller fallback.
            firebase.push_settings_error = FirebaseError(
                "HTTP 403: Firestore recusou o pedido."
            )
            app._leave_notification(
                firebase, "guest-uid-2", "message", "outra"
            )
            self.assertEqual(len(firebase.notifications_written), 3)


    def test_entry_warnings_and_site_approvals_ring_once(self):
        with tempfile.TemporaryDirectory() as directory:
            output: List[str] = []
            firebase = FakeFirebaseClient()
            firebase.push_settings = dict(self.PUSH_SETTINGS)
            app = self._signed_in_app(directory, firebase, output)

            with patch(
                "caoatrevido_os.webpush.send_web_push", return_value=201
            ) as send:
                # First poll seeds existing alerts; a pending
                # site approval rings straight away.
                firebase.alert_documents = [
                    {
                        "alertId": "old-alert",
                        "type": "site_login_new_device",
                        "deviceName": "Chrome · Windows",
                    }
                ]
                firebase.approval_documents = [
                    {
                        "requestId": "req-site",
                        "status": "pending",
                        "source": "site",
                        "deviceName": "Chrome · Windows",
                    },
                    {
                        "requestId": "req-os",
                        "status": "pending",
                        "source": "os",
                        "deviceName": "PC",
                    },
                ]
                self.assertEqual(
                    app.maybe_check_notifications(force=True), 1
                )
                # A new entry warning rings; nothing repeats.
                firebase.alert_documents.insert(
                    0,
                    {
                        "alertId": "new-alert",
                        "type": "revoked_web_device_login",
                        "deviceName": "Safari · iPhone",
                    },
                )
                self.assertEqual(
                    app.maybe_check_notifications(force=True), 1
                )
                self.assertEqual(
                    app.maybe_check_notifications(force=True), 0
                )
            payloads = [call[0][1] for call in send.call_args_list]
            self.assertEqual(payloads[0]["tag"], "approval-req-site")
            self.assertIn("quer entrar no site", payloads[0]["body"])
            self.assertEqual(payloads[1]["tag"], "alert-new-alert")
            self.assertIn("revogado", payloads[1]["title"])


class LanguageTests(unittest.TestCase):
    """Per-account language: the site, terminal and desktop follow it."""

    def _make_app(self, directory, firebase, output):
        inputs = iter(["1", "cloud@example.com"])
        app = TerminalApp(
            project_root=Path(directory),
            input_fn=lambda _prompt: next(inputs),
            password_fn=lambda _prompt: "correct-horse-123",
            output_fn=output.append,
            firebase_client=firebase,
        )
        app.store.create_account("miguel", "correct-horse")
        return app

    def _signed_in_app(self, directory, firebase, output):
        app = self._make_app(directory, firebase, output)
        app.current_user_id = "firebase-uid-1"
        app.current_user_email = "cloud@example.com"
        return app

    def test_signin_with_en_setting_applies_english_greeting(self):
        with tempfile.TemporaryDirectory() as directory:
            output: List[str] = []
            firebase = FakeFirebaseClient()
            firebase.device_record = {"activated": True, "revoked": False}
            firebase.language_setting = "en"
            app = self._make_app(directory, firebase, output)

            self.assertEqual(app._login(), "firebase-uid-1")
            self.assertEqual(app.language, "en")
            self.assertIn(
                "Firebase session started for cloud@example.com.", output
            )
            self.assertNotIn("Sessão Firebase iniciada", "\n".join(output))

    def test_signin_with_pt_setting_stays_portuguese(self):
        with tempfile.TemporaryDirectory() as directory:
            output: List[str] = []
            firebase = FakeFirebaseClient()
            firebase.device_record = {"activated": True, "revoked": False}
            firebase.language_setting = "pt"
            app = self._make_app(directory, firebase, output)

            self.assertEqual(app._login(), "firebase-uid-1")
            self.assertEqual(app.language, "pt")
            self.assertIn(
                "Sessão Firebase iniciada para cloud@example.com.", output
            )

    def test_signin_without_setting_stays_portuguese(self):
        with tempfile.TemporaryDirectory() as directory:
            output: List[str] = []
            firebase = FakeFirebaseClient()
            firebase.device_record = {"activated": True, "revoked": False}
            firebase.language_setting = None
            app = self._make_app(directory, firebase, output)

            self.assertEqual(app._login(), "firebase-uid-1")
            self.assertEqual(app.language, "pt")

    def test_signin_with_unreadable_setting_falls_back_to_portuguese(self):
        with tempfile.TemporaryDirectory() as directory:
            output: List[str] = []
            firebase = FakeFirebaseClient()
            firebase.device_record = {"activated": True, "revoked": False}
            firebase.language_setting_error = FirebaseError(
                "HTTP 403: Firestore recusou o pedido."
            )
            app = self._make_app(directory, firebase, output)

            # A language failure never blocks a sign-in that
            # already succeeded: the session just stays in
            # Portuguese (the rules are probably not published yet).
            self.assertEqual(app._login(), "firebase-uid-1")
            self.assertEqual(app.language, "pt")

    def test_language_command_shows_current_language(self):
        with tempfile.TemporaryDirectory() as directory:
            output: List[str] = []
            firebase = FakeFirebaseClient()
            app = self._signed_in_app(directory, firebase, output)

            result = app.engine.execute("language")
            self.assertEqual(result.action, "language")
            app.perform_action(result, "firebase-uid-1")
            self.assertIn("Idioma atual: Português.", output)

            app.language = "en"
            result = app.engine.execute("language")
            app.perform_action(result, "firebase-uid-1")
            self.assertIn("Current language: English.", output)

    def test_language_en_writes_setting_and_switches(self):
        with tempfile.TemporaryDirectory() as directory:
            output: List[str] = []
            firebase = FakeFirebaseClient()
            app = self._signed_in_app(directory, firebase, output)

            result = app.engine.execute("language en")
            self.assertEqual(result.action, "language:set:en")
            app.perform_action(result, "firebase-uid-1")

            self.assertEqual(
                firebase.language_written, [("firebase-uid-1", "en")]
            )
            self.assertEqual(app.language, "en")
            self.assertIn("Language changed to English.", output)

    def test_language_pt_switches_back(self):
        with tempfile.TemporaryDirectory() as directory:
            output: List[str] = []
            firebase = FakeFirebaseClient()
            app = self._signed_in_app(directory, firebase, output)
            app.language = "en"

            result = app.engine.execute("language pt")
            app.perform_action(result, "firebase-uid-1")

            self.assertEqual(
                firebase.language_written, [("firebase-uid-1", "pt")]
            )
            self.assertEqual(app.language, "pt")
            self.assertIn("Idioma alterado para Português.", output)

    def test_language_invalid_code_is_rejected_without_writing(self):
        with tempfile.TemporaryDirectory() as directory:
            output: List[str] = []
            firebase = FakeFirebaseClient()
            app = self._signed_in_app(directory, firebase, output)

            result = app.engine.execute("language fr")
            self.assertIsNone(result.action)
            self.assertIn("Idioma inválido", result.output)
            self.assertEqual(firebase.language_written, [])
            self.assertEqual(app.language, "pt")

    def test_language_too_many_arguments_shows_usage(self):
        with tempfile.TemporaryDirectory() as directory:
            output: List[str] = []
            firebase = FakeFirebaseClient()
            app = self._signed_in_app(directory, firebase, output)

            result = app.engine.execute("language pt en")
            self.assertIsNone(result.action)
            self.assertIn("Uso: language [pt|en]", result.output)
            self.assertEqual(firebase.language_written, [])

    def test_language_change_without_firebase_session_is_refused(self):
        with tempfile.TemporaryDirectory() as directory:
            output: List[str] = []
            firebase = FakeFirebaseClient()
            firebase.is_authenticated = False
            app = self._make_app(directory, firebase, output)
            app.current_user_id = ""

            result = app.engine.execute("language en")
            app.perform_action(result, "miguel")

            self.assertEqual(firebase.language_written, [])
            self.assertEqual(app.language, "pt")
            self.assertIn(
                "É preciso ter sessão iniciada no Firebase para mudar o idioma.",
                output,
            )

    def test_language_write_failure_keeps_current_language(self):
        with tempfile.TemporaryDirectory() as directory:
            output: List[str] = []
            firebase = FakeFirebaseClient()
            firebase.language_setting_error = FirebaseError(
                "HTTP 403: Firestore recusou o pedido."
            )
            app = self._signed_in_app(directory, firebase, output)

            result = app.engine.execute("language en")
            app.perform_action(result, "firebase-uid-1")

            self.assertEqual(app.language, "pt")
            self.assertIn(
                "Não foi possível guardar o idioma. Tenta novamente.", output
            )

    def test_language_is_allowed_in_safety_mode(self):
        # A harmless user preference, like `lock timeout`: it only
        # touches the signed-in user's own settings document.
        engine = CommandEngine()
        self.assertEqual(
            engine.execute("language", safe_mode=True).action, "language"
        )
        self.assertEqual(
            engine.execute("language en", safe_mode=True).action,
            "language:set:en",
        )

    def test_engine_without_language_defaults_to_portuguese(self):
        engine = CommandEngine()
        result = engine.execute("language xx")
        self.assertIn("Idioma inválido", result.output)

    def test_language_change_on_site_is_picked_up_by_cloud_restore(self):
        with tempfile.TemporaryDirectory() as directory:
            output: List[str] = []
            firebase = FakeFirebaseClient()
            firebase.language_setting = "en"
            firebase.snapshot_to_download = {
                "version": 2,
                "history": [],
                "files": [],
            }
            app = self._signed_in_app(directory, firebase, output)

            app._cloud_restore("firebase-uid-1")

            self.assertEqual(app.language, "en")


class ProfileTerminalTests(unittest.TestCase):
    """Premium profile: the `perfil` command and the tier loaded at sign-in."""

    def _make_app(self, directory, firebase, output):
        inputs = iter(["1", "cloud@example.com"])
        app = TerminalApp(
            project_root=Path(directory),
            input_fn=lambda _prompt: next(inputs),
            password_fn=lambda _prompt: "correct-horse-123",
            output_fn=output.append,
            firebase_client=firebase,
        )
        app.store.create_account("miguel", "correct-horse")
        return app

    def _signed_in_app(self, directory, firebase, output):
        app = self._make_app(directory, firebase, output)
        app.current_user_id = "firebase-uid-1"
        app.current_user_email = "cloud@example.com"
        return app

    def test_perfil_command_parses_show_and_sets(self):
        engine = CommandEngine(
            is_admin=lambda: False,
            language_fn=lambda key, **values: translate(key, "pt", **values),
        )
        self.assertEqual(engine.execute("perfil").action, "perfil:show")
        self.assertEqual(
            engine.execute("perfil nome Cao Atrevido").action,
            "perfil:set:name:Cao Atrevido",
        )
        self.assertEqual(
            engine.execute("perfil bio Olá a todos").action,
            "perfil:set:bio:Olá a todos",
        )
        self.assertEqual(
            engine.execute("perfil cor azul").action, "perfil:set:color:azul"
        )
        # Colons survive in a name or bio, like in chat messages.
        self.assertEqual(
            engine.execute("perfil nome A: B").action, "perfil:set:name:A: B"
        )

    def test_perfil_rejects_bad_name_bio_and_color(self):
        engine = CommandEngine(
            is_admin=lambda: False,
            language_fn=lambda key, **values: translate(key, "pt", **values),
        )
        self.assertIsNone(engine.execute("perfil nome").action)
        self.assertIn("1 a 30", engine.execute("perfil nome").output)
        self.assertIsNone(engine.execute("perfil nome " + "x" * 31).action)
        self.assertIsNone(
            engine.execute("perfil bio " + "x" * 201).action
        )
        result = engine.execute("perfil cor #ff0000")
        self.assertIsNone(result.action)
        self.assertIn("Cores:", result.output)
        self.assertIsNone(engine.execute("perfil cor").action)
        self.assertIn("Uso: perfil", engine.execute("perfil nada").output)

    def test_perfil_is_a_safe_command(self):
        engine = CommandEngine()
        self.assertEqual(
            engine.execute("perfil", safe_mode=True).action, "perfil:show"
        )
        self.assertEqual(
            engine.execute("perfil nome Cao", safe_mode=True).action,
            "perfil:set:name:Cao",
        )

    def test_signin_loads_tier_from_grant_and_links(self):
        with tempfile.TemporaryDirectory() as directory:
            output: List[str] = []
            firebase = FakeFirebaseClient()
            firebase.device_record = {"activated": True, "revoked": False}
            firebase.linked_accounts = [
                {"provider": "usc", "verified": True},
                {"provider": "pixlet", "verified": True},
            ]
            app = self._make_app(directory, firebase, output)

            self.assertEqual(app._login(), "firebase-uid-1")
            self.assertEqual(app.premium_tier, "premium")
            self.assertIsNone(app.profile)

    def test_perfil_show_and_set_name_bio(self):
        with tempfile.TemporaryDirectory() as directory:
            output: List[str] = []
            firebase = FakeFirebaseClient()
            firebase.premium_grant = {"level": "starter", "active": True}
            firebase.profiles = {
                "firebase-uid-1": {
                    "displayName": "Cao",
                    "bio": "Olá!",
                    "accentColor": "laranja",
                    "tier": "starter",
                }
            }
            app = self._signed_in_app(directory, firebase, output)
            app.premium_tier = "starter"
            app.profile = firebase.profiles["firebase-uid-1"]

            result = app.engine.execute("perfil")
            app.perform_action(result, "firebase-uid-1")
            self.assertIn("Nome: Cao", output)
            self.assertIn("Bio: Olá!", output)
            self.assertIn("Nível: Premium Starter", output)
            # No nick yet: one is assigned from the display name,
            # claimed in the registry and shown.
            self.assertTrue(
                any("@nick: @cao" in line for line in output), output
            )
            self.assertEqual(firebase.nicks, {"cao": "firebase-uid-1"})

            result = app.engine.execute("perfil nome Novo Nome")
            app.perform_action(result, "firebase-uid-1")
            # Two writes: the @nick assignment above, then the name
            # change — which preserves the claimed nick.
            self.assertEqual(
                firebase.profile_written,
                [
                    (
                        "firebase-uid-1",
                        "Cao",
                        "Olá!",
                        "laranja",
                        "starter",
                        "cao",
                    ),
                    (
                        "firebase-uid-1",
                        "Novo Nome",
                        "Olá!",
                        "laranja",
                        "starter",
                        "cao",
                    ),
                ],
            )
            self.assertIn("Nome guardado: Novo Nome", output)

            result = app.engine.execute("perfil bio Nova bio")
            app.perform_action(result, "firebase-uid-1")
            self.assertEqual(
                firebase.profile_written[-1][2], "Nova bio"
            )
            self.assertIn("Bio guardada.", output)

    def test_perfil_color_is_gated_on_premium(self):
        with tempfile.TemporaryDirectory() as directory:
            output: List[str] = []
            firebase = FakeFirebaseClient()
            app = self._signed_in_app(directory, firebase, output)
            app.premium_tier = "starter"
            app.profile = {
                "displayName": "Cao",
                "bio": "",
                "accentColor": "laranja",
                "tier": "starter",
            }

            result = app.engine.execute("perfil cor azul")
            app.perform_action(result, "firebase-uid-1")
            self.assertEqual(getattr(firebase, "profile_written", []), [])
            self.assertIn("só para Premium e Premium Plus", output[-1])

            # Premium users may pick a color; it is written with the
            # session tier, so the rules accept it.
            app.premium_tier = "premium"
            result = app.engine.execute("perfil cor azul")
            app.perform_action(result, "firebase-uid-1")
            self.assertEqual(
                firebase.profile_written,
                [("firebase-uid-1", "Cao", "", "azul", "premium", "")],
            )
            self.assertEqual(app.premium_accent_hex(), "#3478f6")
            self.assertIn("Cor guardada: azul", output)

    def test_perfil_without_a_profile_creates_one_with_the_default_name(self):
        with tempfile.TemporaryDirectory() as directory:
            output: List[str] = []
            firebase = FakeFirebaseClient()
            app = self._signed_in_app(directory, firebase, output)
            app.premium_tier = "premium"
            app.profile = None

            result = app.engine.execute("perfil cor roxo")
            app.perform_action(result, "firebase-uid-1")
            # The name defaults to the email local part ("cloud").
            self.assertEqual(
                firebase.profile_written,
                [("firebase-uid-1", "cloud", "", "roxo", "premium", "")],
            )

    def test_perfil_without_signin_is_refused(self):
        with tempfile.TemporaryDirectory() as directory:
            output: List[str] = []
            firebase = FakeFirebaseClient()
            app = self._signed_in_app(directory, firebase, output)
            app.firebase_client.is_authenticated = False

            result = app.engine.execute("perfil")
            app.perform_action(result, "firebase-uid-1")
            self.assertIn("Precisas de sessão iniciada", output[-1])

    def test_perfil_show_without_a_profile_creates_one_with_a_nick(self):
        # Showing the profile assigns the @nick ("dado pelo
        # site"): with no profile yet, one is created with the
        # default name and a generated nick, so the user is
        # findable by @nick from the start.
        with tempfile.TemporaryDirectory() as directory:
            output: List[str] = []
            firebase = FakeFirebaseClient()
            app = self._signed_in_app(directory, firebase, output)
            app.premium_tier = "free"
            app.profile = None

            result = app.engine.execute("perfil")
            app.perform_action(result, "firebase-uid-1")
            self.assertIn("Nome: cloud", output)
            self.assertTrue(
                any("@nick: @cloud" in line for line in output), output
            )
            self.assertEqual(
                firebase.nicks, {"cloud": "firebase-uid-1"}
            )

    def test_perfil_nick_command_parses_and_validates(self):
        engine = CommandEngine(
            is_admin=lambda: False,
            language_fn=lambda key, **values: translate(key, "pt", **values),
        )
        self.assertEqual(
            engine.execute("perfil nick maria_2").action,
            "perfil:set:nick:maria_2",
        )
        self.assertEqual(
            engine.execute("perfil nick @Maria").action,
            "perfil:set:nick:maria",
        )
        result = engine.execute("perfil nick ab")
        self.assertIsNone(result.action)
        self.assertIn("Nick inválido", result.output)
        self.assertIsNone(engine.execute("perfil nick").action)

    def test_perfil_nick_change_claims_new_and_frees_old(self):
        with tempfile.TemporaryDirectory() as directory:
            output: List[str] = []
            firebase = FakeFirebaseClient()
            firebase.nicks = {"cao": "firebase-uid-1", "maria": "uid-9"}
            firebase.profiles = {
                "firebase-uid-1": {
                    "displayName": "Cao",
                    "bio": "",
                    "accentColor": "laranja",
                    "tier": "free",
                    "nick": "cao",
                }
            }
            app = self._signed_in_app(directory, firebase, output)
            app.profile = dict(firebase.profiles["firebase-uid-1"])

            # A taken nick is refused and nothing changes.
            result = app.engine.execute("perfil nick maria")
            app.perform_action(result, "firebase-uid-1")
            self.assertTrue(
                any("já está ocupado" in line for line in output), output
            )
            self.assertEqual(app.profile["nick"], "cao")
            self.assertEqual(firebase.nicks["cao"], "firebase-uid-1")

            # A free nick is claimed, saved and the old one freed.
            output.clear()
            result = app.engine.execute("perfil nick cao_novo")
            app.perform_action(result, "firebase-uid-1")
            self.assertIn("@nick guardado: @cao_novo", output)
            self.assertEqual(app.profile["nick"], "cao_novo")
            self.assertNotIn("cao", firebase.nicks)
            self.assertEqual(
                firebase.nicks["cao_novo"], "firebase-uid-1"
            )
            self.assertEqual(
                firebase.profile_written[-1][5], "cao_novo"
            )


class PptTerminalTests(unittest.TestCase):
    """Pedra-papel-tesoura: premium-only terminal game, session score."""

    def _make_app(self, directory, firebase, output):
        inputs = iter(["1", "cloud@example.com"])
        app = TerminalApp(
            project_root=Path(directory),
            input_fn=lambda _prompt: next(inputs),
            password_fn=lambda _prompt: "correct-horse-123",
            output_fn=output.append,
            firebase_client=firebase,
        )
        app.store.create_account("miguel", "correct-horse")
        return app

    def _signed_in_app(self, directory, firebase, output):
        app = self._make_app(directory, firebase, output)
        app.current_user_id = "firebase-uid-1"
        app.current_user_email = "cloud@example.com"
        return app

    def _engine(self, premium):
        return CommandEngine(
            is_admin=lambda: False,
            is_premium=lambda: premium,
            language_fn=lambda key, **values: translate(key, "pt", **values),
        )

    def test_ppt_is_hidden_from_help_for_free_users(self):
        engine = self._engine(False)
        self.assertNotIn("ppt", engine.execute("help").output)
        self.assertIn(
            "Comando desconhecido", engine.execute("help ppt").output
        )
        result = engine.execute("ppt pedra")
        self.assertIsNone(result.action)
        self.assertIn("só para Premium e Premium Plus", result.output)
        self.assertIn("Liga as tuas contas USC e Pixlet", result.output)

    def test_ppt_is_listed_and_runs_for_premium_users(self):
        engine = self._engine(True)
        self.assertIn("ppt", engine.execute("help").output)
        self.assertIn(
            "Pedra-papel-tesoura", engine.execute("help ppt").output
        )
        self.assertEqual(engine.execute("ppt pedra").action, "ppt:play:pedra")
        self.assertEqual(engine.execute("ppt").action, "ppt:score")
        self.assertIsNone(engine.execute("ppt banana").action)
        self.assertIn("Uso: ppt", engine.execute("ppt banana").output)
        self.assertIsNone(engine.execute("ppt pedra papel").action)

    def test_ppt_is_a_safe_command(self):
        engine = self._engine(True)
        self.assertEqual(
            engine.execute("ppt", safe_mode=True).action, "ppt:score"
        )

    def test_ppt_round_updates_the_session_score(self):
        with tempfile.TemporaryDirectory() as directory:
            output: List[str] = []
            firebase = FakeFirebaseClient()
            app = self._signed_in_app(directory, firebase, output)
            app.premium_tier = "premium"

            # A fixed computer throw, so the result is deterministic.
            class FixedRng:
                def __init__(self, value):
                    self.value = value

                def choice(self, _seq):
                    return self.value

            app._play_ppt("pedra", FixedRng("tesoura"))
            self.assertEqual(app._ppt_score, {"wins": 1, "losses": 0, "draws": 0})
            self.assertIn("Tu: Pedra · Computador: Tesoura", output[-1])
            self.assertIn("Ganhaste!", output[-1])
            self.assertIn("1 vitórias, 0 derrotas, 0 empates", output[-1])

            app._play_ppt("pedra", FixedRng("papel"))
            self.assertEqual(app._ppt_score["losses"], 1)
            self.assertIn("Perdeste!", output[-1])

            app._play_ppt("pedra", FixedRng("pedra"))
            self.assertEqual(app._ppt_score["draws"], 1)
            self.assertIn("Empate!", output[-1])

    def test_ppt_score_shows_empty_and_filled(self):
        with tempfile.TemporaryDirectory() as directory:
            output: List[str] = []
            firebase = FakeFirebaseClient()
            app = self._signed_in_app(directory, firebase, output)
            app.premium_tier = "premium"

            result = app.engine.execute("ppt")
            self.assertEqual(result.action, "ppt:score")
            app.perform_action(result, "firebase-uid-1")
            self.assertIn("Ainda não jogaste", output[-1])

            app._ppt_score = {"wins": 2, "losses": 1, "draws": 0}
            app.perform_action(result, "firebase-uid-1")
            self.assertIn("2 vitórias, 1 derrotas, 0 empates", output[-1])

    def test_ppt_refuses_free_users_at_the_terminal_too(self):
        with tempfile.TemporaryDirectory() as directory:
            output: List[str] = []
            firebase = FakeFirebaseClient()
            app = self._signed_in_app(directory, firebase, output)
            app.premium_tier = "free"

            result = app.engine.execute("ppt pedra")
            self.assertIsNone(result.action)
            app.perform_action(result, "firebase-uid-1")
            self.assertEqual(app._ppt_score, {"wins": 0, "losses": 0, "draws": 0})

    def test_ppt_completion_only_for_premium_users(self):
        with tempfile.TemporaryDirectory() as directory:
            output: List[str] = []
            firebase = FakeFirebaseClient()
            app = self._signed_in_app(directory, firebase, output)
            app.premium_tier = "free"
            self.assertNotIn("ppt", app._completion_candidates("pp"))
            self.assertEqual(app._completion_candidates("ppt "), [])
            app.premium_tier = "premium"
            self.assertIn("ppt", app._completion_candidates("pp"))
            self.assertEqual(
                app._completion_candidates("ppt "),
                ["pedra", "papel", "tesoura"],
            )
            self.assertEqual(
                app._completion_candidates("ppt pe"), ["pedra"]
            )


class PunishmentTests(unittest.TestCase):
    """Phase 5: hack warnings and punishments (warn/suspend/ban)."""

    def _make_app(self, directory, firebase, output):
        inputs = iter(["1", "cloud@example.com"])
        app = TerminalApp(
            project_root=Path(directory),
            input_fn=lambda _prompt: next(inputs),
            password_fn=lambda _prompt: "correct-horse-123",
            output_fn=output.append,
            firebase_client=firebase,
        )
        app.store.create_account("miguel", "correct-horse")
        return app

    def test_warn_is_recorded_and_shown_after_login_without_blocking(
        self,
    ):
        with tempfile.TemporaryDirectory() as directory:
            output: List[str] = []
            firebase = FakeFirebaseClient()
            firebase.device_record = {"activated": True, "revoked": False}
            firebase.set_punishment(
                "firebase-uid-1", "warn", "primeiro aviso", "admin-uid"
            )
            app = self._make_app(directory, firebase, output)

            self.assertEqual(app._login(), "firebase-uid-1")
            self.assertFalse(firebase.logged_out)
            self.assertTrue(
                any("Aviso do administrador: primeiro aviso" in line for line in output),
                output,
            )

    def test_suspend_blocks_login_with_the_reason(self):
        with tempfile.TemporaryDirectory() as directory:
            output: List[str] = []
            firebase = FakeFirebaseClient()
            firebase.device_record = {"activated": True, "revoked": False}
            firebase.set_punishment(
                "firebase-uid-1", "suspend", "conta suspensa", "admin-uid"
            )
            app = self._make_app(directory, firebase, output)

            self.assertIsNone(app._login())
            self.assertTrue(firebase.logged_out)
            self.assertEqual(firebase.access_log_written, [])
            self.assertTrue(any("suspensa" in line for line in output), output)
            self.assertTrue(
                any("conta suspensa" in line for line in output), output
            )

    def test_ban_blocks_login_and_revokes_devices_and_removes_premium(
        self,
    ):
        with tempfile.TemporaryDirectory() as directory:
            output: List[str] = []
            firebase = FakeFirebaseClient()
            firebase.device_record = {"activated": True, "revoked": False}
            firebase.devices = [
                {"uid": "firebase-uid-1", "deviceId": "device-a"},
                {"uid": "firebase-uid-1", "deviceId": "device-b"},
                {"uid": "other-uid", "deviceId": "device-c"},
            ]
            app = self._make_app(directory, firebase, output)

            app._admin_punish("firebase-uid-1", "ban", "conta banida")
            self.assertEqual(
                firebase.revoked_devices, ["device-a", "device-b"]
            )
            self.assertEqual(firebase.premium_deleted, ["firebase-uid-1"])
            self.assertTrue(any("banida" in line for line in output), output)

            self.assertIsNone(app._login())
            self.assertTrue(firebase.logged_out)
            self.assertTrue(any("banida" in line for line in output), output)

    def test_unpunish_lifts_it_and_login_works_again(self):
        with tempfile.TemporaryDirectory() as directory:
            output: List[str] = []
            firebase = FakeFirebaseClient()
            firebase.device_record = {"activated": True, "revoked": False}
            firebase.set_punishment(
                "firebase-uid-1", "suspend", "conta suspensa", "admin-uid"
            )
            app = self._make_app(directory, firebase, output)

            self.assertIsNone(app._login())
            app._admin_unpunish("firebase-uid-1")
            # A second login needs fresh inputs (the local account
            # already exists, so the second app skips creating it).
            inputs2 = iter(["1", "cloud@example.com"])
            app2 = TerminalApp(
                project_root=Path(directory),
                input_fn=lambda _prompt: next(inputs2),
                password_fn=lambda _prompt: "correct-horse-123",
                output_fn=output.append,
                firebase_client=firebase,
            )
            self.assertEqual(app2._login(), "firebase-uid-1")
            self.assertTrue(
                any("levantada" in line for line in output), output
            )

    def test_punishment_mid_session_is_found_at_the_next_check(self):
        with tempfile.TemporaryDirectory() as directory:
            output: List[str] = []
            firebase = FakeFirebaseClient()
            firebase.device_record = {"activated": True, "revoked": False}
            app = self._make_app(directory, firebase, output)

            self.assertEqual(app._login(), "firebase-uid-1")
            self.assertIsNone(app.maybe_check_punishment(force=True))
            firebase.set_punishment(
                "firebase-uid-1", "suspend", "conta suspensa", "admin-uid"
            )
            found = app.maybe_check_punishment(force=True)
            self.assertIsNotNone(found)
            self.assertEqual(found["type"], "suspend")
            self.assertEqual(found["reason"], "conta suspensa")
            # Lifting it clears the record at the next check.
            firebase.delete_punishment("firebase-uid-1")
            self.assertIsNone(app.maybe_check_punishment(force=True))

    def test_unreadable_punishment_fails_open(self):
        with tempfile.TemporaryDirectory() as directory:
            output: List[str] = []
            firebase = FakeFirebaseClient()
            firebase.device_record = {"activated": True, "revoked": False}
            firebase.punishment_error = FirebaseError(
                "HTTP 403: Firestore recusou o pedido."
            )
            app = self._make_app(directory, firebase, output)

            self.assertEqual(app._login(), "firebase-uid-1")
            self.assertFalse(firebase.logged_out)

    def test_admin_warnings_lists_warnings_newest_first(self):
        with tempfile.TemporaryDirectory() as directory:
            output: List[str] = []
            firebase = FakeFirebaseClient()
            firebase.hack_warnings = [
                {
                    "reporterUid": "user-3",
                    "warningId": "warning-1",
                    "targetUid": "",
                    "message": "A minha conta foi atacada.",
                    "email": "user@example.com",
                    "createdAt": "2026-12-11T10:00:00Z",
                }
            ]
            app = self._make_app(directory, firebase, output)

            app._show_admin_warnings()
            self.assertTrue(
                any("A minha conta foi atacada." in line for line in output),
                output,
            )
            self.assertTrue(any("user@example.com" in line for line in output), output)

            output.clear()
            firebase.hack_warnings = []
            app._show_admin_warnings()
            self.assertTrue(
                any("Ainda não há avisos" in line for line in output), output
            )

    def test_admin_punish_rejects_bad_reason_without_writing(self):
        with tempfile.TemporaryDirectory() as directory:
            output: List[str] = []
            firebase = FakeFirebaseClient()
            app = self._make_app(directory, firebase, output)

            app._admin_punish("uid-1", "suspend", "ok")
            self.assertEqual(firebase.punishments, {})
            app._admin_punish("uid-1", "mega", "motivo válido")
            self.assertEqual(firebase.punishments, {})
            self.assertTrue(any("Uso:" in line for line in output), output)

    def test_non_admin_cannot_punish_or_list_warnings(self):
        from caoatrevido_os.commands import CommandEngine

        engine = CommandEngine(is_admin=lambda: False)
        for command in (
            "admin warnings",
            "admin punish uid-1 warn motivo",
            "admin unpunish uid-1",
            "admin punishments",
        ):
            self.assertIsNone(engine.execute(command).action, command)


class AdminModeTests(unittest.TestCase):
    """Phase 6: python main.py --admin (admin-only terminal entry)."""

    def _make_app(self, directory, firebase, output, admin_mode=True):
        from caoatrevido_os.admin import ADMIN_UID

        inputs = iter(["1", "cloud@example.com"])
        app = TerminalApp(
            project_root=Path(directory),
            input_fn=lambda _prompt: next(inputs),
            password_fn=lambda _prompt: "correct-horse-123",
            output_fn=output.append,
            firebase_client=firebase,
            admin_mode=admin_mode,
        )
        app.store.create_account("miguel", "correct-horse")
        return app, ADMIN_UID

    def test_admin_uid_signs_in_and_reaches_the_admin_terminal(self):
        with tempfile.TemporaryDirectory() as directory:
            output: List[str] = []
            firebase = FakeFirebaseClient()
            firebase.device_record = {"activated": True, "revoked": False}
            app, admin_uid = self._make_app(directory, firebase, output)
            firebase.local_id = admin_uid

            self.assertEqual(app._login(), admin_uid)
            self.assertFalse(firebase.logged_out)
            # Admin commands are available in the session.
            result = app.engine.execute("admin status")
            self.assertEqual(result.action, "admin:status")

    def test_non_admin_is_signed_out_and_refused_with_the_exact_message(
        self,
    ):
        with tempfile.TemporaryDirectory() as directory:
            output: List[str] = []
            firebase = FakeFirebaseClient()
            firebase.device_record = {"activated": True, "revoked": False}
            app, _admin_uid = self._make_app(directory, firebase, output)

            self.assertIsNone(app._login())
            self.assertTrue(firebase.logged_out)
            self.assertTrue(
                any(
                    "Esta entrada é só para o administrador do C_A OS." in line
                    for line in output
                ),
                output,
            )
            self.assertFalse(
                any("Terminal de administração" in line for line in output),
                output,
            )

    def test_non_admin_never_reaches_the_terminal_or_the_desktop(self):
        with tempfile.TemporaryDirectory() as directory:
            output: List[str] = []
            firebase = FakeFirebaseClient()
            firebase.device_record = {"activated": True, "revoked": False}
            app, _admin_uid = self._make_app(directory, firebase, output)

            # run() returns at once: the refused login ends the app,
            # it does not loop back to another login prompt.
            app.run()
            self.assertTrue(firebase.logged_out)
            self.assertTrue(
                any(
                    "Esta entrada é só para o administrador do C_A OS." in line
                    for line in output
                ),
                output,
            )
            self.assertFalse(app._in_session)

    def test_admin_run_shows_admin_status_once_at_start(self):
        with tempfile.TemporaryDirectory() as directory:
            output: List[str] = []
            firebase = FakeFirebaseClient()
            firebase.device_record = {"activated": True, "revoked": False}
            inputs = iter(["1", "cloud@example.com", "off"])
            app, admin_uid = self._make_app(directory, firebase, output)
            firebase.local_id = admin_uid
            app.input_fn = lambda _prompt: next(inputs)

            app.run()
            joined = "\n".join(output)
            self.assertIn("Terminal de administração — C_A OS", joined)
            self.assertIn("Admin: sim (UID verificado)", joined)
            # Shown once, not once per command.
            self.assertEqual(
                joined.count("Terminal de administração — C_A OS"), 1
            )

    def test_revoked_device_is_refused_before_the_admin_gate(self):
        with tempfile.TemporaryDirectory() as directory:
            output: List[str] = []
            firebase = FakeFirebaseClient()
            firebase.device_record = {"activated": True, "revoked": True}
            app, admin_uid = self._make_app(directory, firebase, output)
            firebase.local_id = admin_uid

            self.assertIsNone(app._login())
            self.assertTrue(firebase.logged_out)
            self.assertTrue(any("revogado" in line for line in output), output)
            self.assertFalse(
                any(
                    "Esta entrada é só para o administrador" in line
                    for line in output
                ),
                output,
            )

    def test_suspended_admin_is_refused_before_the_admin_gate(self):
        with tempfile.TemporaryDirectory() as directory:
            output: List[str] = []
            firebase = FakeFirebaseClient()
            firebase.device_record = {"activated": True, "revoked": False}
            app, admin_uid = self._make_app(directory, firebase, output)
            firebase.local_id = admin_uid
            firebase.set_punishment(
                admin_uid, "suspend", "conta suspensa", admin_uid
            )

            self.assertIsNone(app._login())
            self.assertTrue(firebase.logged_out)
            self.assertTrue(any("suspensa" in line for line in output), output)
            self.assertFalse(
                any(
                    "Esta entrada é só para o administrador" in line
                    for line in output
                ),
                output,
            )

    def test_wrong_password_and_lockout_behave_as_the_normal_flow(self):
        with tempfile.TemporaryDirectory() as directory:
            output: List[str] = []
            firebase = FakeFailingFirebaseClient()
            firebase.device_record = {"activated": True, "revoked": False}
            app, _admin_uid = self._make_app(directory, firebase, output)
            # Five failed attempts: the prompt is offered again after
            # each one until the lockout.
            attempts = iter(["1", "cloud@example.com"] * 5)
            app.input_fn = lambda _prompt: next(attempts)

            self.assertIsNone(app._login())
            self.assertEqual(app._failed_firebase_logins, 5)
            # The normal flow: the lockout message, not the admin
            # refusal — the gate was never reached, the password was.
            self.assertTrue(
                any("Demasiadas tentativas" in line for line in output),
                output,
            )
            self.assertFalse(
                any(
                    "Esta entrada é só para o administrador" in line
                    for line in output
                ),
                output,
            )

    def test_safety_mode_still_blocks_admin_commands_in_admin_mode(self):
        with tempfile.TemporaryDirectory() as directory:
            output: List[str] = []
            firebase = FakeFirebaseClient()
            firebase.device_record = {"activated": True, "revoked": False}
            app, admin_uid = self._make_app(directory, firebase, output)
            firebase.local_id = admin_uid

            self.assertEqual(app._login(), admin_uid)
            result = app.engine.execute("admin status", safe_mode=True)
            self.assertIsNone(result.action)
            self.assertIn("Modo de segurança ativo", result.output)



class PresenceDirectoryTerminalTests(unittest.TestCase):
    """Batch B in the terminal: presence, directory, minecraft."""

    def _make_app(self, directory, firebase, output):
        inputs = iter(["1", "cloud@example.com"])
        app = TerminalApp(
            project_root=Path(directory),
            input_fn=lambda _prompt: next(inputs),
            password_fn=lambda _prompt: "correct-horse-123",
            output_fn=output.append,
            firebase_client=firebase,
        )
        app.store.create_account("miguel", "correct-horse")
        return app

    def _signed_in_app(self, directory, firebase, output):
        app = self._make_app(directory, firebase, output)
        app.current_user_id = "firebase-uid-1"
        app.current_user_email = "cloud@example.com"
        return app

    def test_perfil_minecraft_parses_and_rejects(self):
        engine = CommandEngine()
        self.assertEqual(
            engine.execute("perfil minecraft Cao_Atrevido").action,
            "perfil:set:minecraft:Cao_Atrevido",
        )
        self.assertEqual(
            engine.execute("perfil minecraft -").action,
            "perfil:set:minecraft:",
        )
        for bad in ("perfil minecraft ab", "perfil minecraft nome!x",
                    "perfil minecraft"):
            self.assertIsNone(engine.execute(bad).action, bad)

    def test_login_publishes_presence_and_logout_clears_it(self):
        with tempfile.TemporaryDirectory() as directory:
            output: List[str] = []
            firebase = FakeFirebaseClient()
            firebase.device_record = {"activated": True, "revoked": False}
            app = self._make_app(directory, firebase, output)
            self.assertEqual(app._login(), "firebase-uid-1")
            self.assertIn(
                ("firebase-uid-1", True), firebase.presence_written
            )
            app.firebase_logout()
            self.assertEqual(
                firebase.presence_written[-1],
                ("firebase-uid-1", False),
            )
            self.assertTrue(firebase.logged_out)

    def test_presence_opt_out_stops_writing(self):
        with tempfile.TemporaryDirectory() as directory:
            firebase = FakeFirebaseClient()
            app = self._signed_in_app(directory, firebase, [])
            app.store._set_app_state_value("presence_opt_out", "1")
            app._write_presence(True)
            self.assertFalse(hasattr(firebase, "presence_written"))

    def test_perfil_minecraft_save_syncs_directory_when_listed(self):
        with tempfile.TemporaryDirectory() as directory:
            output: List[str] = []
            firebase = FakeFirebaseClient()
            firebase.nicks = {"cao": "firebase-uid-1"}
            app = self._signed_in_app(directory, firebase, output)
            app.premium_tier = "premium"
            app.profile = {
                "displayName": "Cao",
                "bio": "",
                "accentColor": "laranja",
                "tier": "premium",
                "nick": "cao",
                "minecraftName": "",
                "listed": True,
            }
            result = app.engine.execute("perfil minecraft Cao_Atrevido")
            app.perform_action(result, "firebase-uid-1")
            self.assertEqual(
                app.profile["minecraftName"], "Cao_Atrevido"
            )
            self.assertEqual(
                firebase.directory_written[-1],
                ("firebase-uid-1", "cao", "Cao", "premium",
                 "Cao_Atrevido"),
            )
            self.assertTrue(
                any("Nome Minecraft guardado" in line for line in output),
                output,
            )
            # Unlisted profiles delete the entry instead.
            app.profile["listed"] = False
            app._sync_directory()
            self.assertEqual(
                firebase.directory_deleted[-1], "firebase-uid-1"
            )

if __name__ == "__main__":
    unittest.main()

class MultiplayerTerminalTests(unittest.TestCase):
    def _make_app(self, directory, firebase, output, uid="firebase-uid-1"):
        app = TerminalApp(
            project_root=Path(directory),
            output_fn=output.append,
            firebase_client=firebase,
        )
        app.current_user_id = uid
        app.current_user_email = firebase.email
        return app

    def _run(self, app, text, username="admin"):
        result = app.engine.execute(text)
        app.perform_action(result, username)
        return result

    def _host_code(self, app, output):
        self._run(app, "multiplayer host")
        joined = "\n".join(output)
        code = joined.split("Código: ")[1].split(".")[0].strip()
        self.assertTrue(code)
        return code

    def test_host_creates_a_waiting_session(self):
        with tempfile.TemporaryDirectory() as directory:
            output: List[str] = []
            firebase = FakeFirebaseClient()
            app = self._make_app(directory, firebase, output)
            code = self._host_code(app, output)
            session = firebase.realtime_database.store.get(
                "games/tictactoe/" + code
            )
            self.assertIsNotNone(session)
            self.assertEqual(session["host"], "firebase-uid-1")
            self.assertEqual(session["status"], "waiting")
            self.assertEqual(session["board"], " " * 9)

    def test_open_lists_waiting_sessions_only(self):
        with tempfile.TemporaryDirectory() as directory:
            output: List[str] = []
            firebase = FakeFirebaseClient()
            app = self._make_app(directory, firebase, output)
            self._run(app, "multiplayer open")
            self.assertTrue(any("Não há sessões" in line for line in output))
            code = self._host_code(app, output)
            output.clear()
            self._run(app, "multiplayer open")
            self.assertTrue(any(code in line for line in output))

    def test_join_and_a_full_game_to_an_x_win(self):
        with tempfile.TemporaryDirectory() as directory:
            output: List[str] = []
            firebase = FakeFirebaseClient()
            host = self._make_app(directory, firebase, output)
            code = self._host_code(host, output)
            guest_output: List[str] = []
            guest = self._make_app(directory, firebase, guest_output, uid="guest-uid-2")
            self._run(guest, "multiplayer join " + code)
            session = firebase.realtime_database.store["games/tictactoe/" + code]
            self.assertEqual(session["status"], "playing")
            self.assertEqual(session["guest"], "guest-uid-2")
            # Guest tries to play first: X moves first.
            self._run(guest, "multiplayer play " + code + " 5")
            self.assertTrue(any("não é a tua vez" in line for line in guest_output))
            # X: 1, O: 5, X: 2, O: 6, X: 3 -> X wins the top row.
            for app, cell in (
                (host, 1),
                (guest, 5),
                (host, 2),
                (guest, 6),
                (host, 3),
            ):
                self._run(app, "multiplayer play " + code + " " + str(cell))
            session = firebase.realtime_database.store["games/tictactoe/" + code]
            self.assertEqual(session["status"], "finished")
            self.assertEqual(session["winner"], "X")
            self.assertTrue(any("Ganhaste" in line for line in output))
            # A finished session refuses further moves.
            self._run(guest, "multiplayer play " + code + " 4")
            self.assertTrue(
                any("adversário ganhou" in line for line in guest_output)
            )

    def test_play_on_an_occupied_cell_is_refused(self):
        with tempfile.TemporaryDirectory() as directory:
            output: List[str] = []
            firebase = FakeFirebaseClient()
            host = self._make_app(directory, firebase, output)
            code = self._host_code(host, output)
            guest = self._make_app(directory, firebase, [], uid="guest-uid-2")
            self._run(guest, "multiplayer join " + code)
            self._run(host, "multiplayer play " + code + " 1")
            self._run(guest, "multiplayer play " + code + " 2")
            output.clear()
            self._run(host, "multiplayer play " + code + " 1")
            self.assertTrue(any("ocupada" in line for line in output))

    def test_join_with_an_unknown_code_reports_not_found(self):
        with tempfile.TemporaryDirectory() as directory:
            output: List[str] = []
            firebase = FakeFirebaseClient()
            app = self._make_app(directory, firebase, output)
            self._run(app, "multiplayer join nope-1234")
            self.assertTrue(any("Não há nenhuma sessão" in line for line in output))

    def test_leave_ends_the_session(self):
        with tempfile.TemporaryDirectory() as directory:
            output: List[str] = []
            firebase = FakeFirebaseClient()
            app = self._make_app(directory, firebase, output)
            code = self._host_code(app, output)
            self._run(app, "multiplayer leave " + code)
            session = firebase.realtime_database.store["games/tictactoe/" + code]
            self.assertEqual(session["status"], "finished")
            self.assertTrue(any("Saíste" in line for line in output))

    def test_unconfigured_database_reports_it_instead_of_crashing(self):
        with tempfile.TemporaryDirectory() as directory:
            output: List[str] = []
            firebase = FakeFirebaseClient()
            firebase.realtime_configured = False
            app = self._make_app(directory, firebase, output)
            self._run(app, "multiplayer host")
            self.assertTrue(
                any("não está configurada" in line for line in output)
            )
            self.assertEqual(firebase.realtime_database.store, {})

    def test_multiplayer_needs_a_firebase_session(self):
        with tempfile.TemporaryDirectory() as directory:
            output: List[str] = []
            firebase = FakeFirebaseClient()
            app = self._make_app(directory, firebase, output)
            app.current_user_id = ""
            self._run(app, "multiplayer host")
            self.assertTrue(
                any("sessão iniciada" in line for line in output)
            )

    def test_multiplayer_is_blocked_in_safety_mode(self):
        with tempfile.TemporaryDirectory() as directory:
            firebase = FakeFirebaseClient()
            app = self._make_app(directory, firebase, [])
            result = app.engine.execute("multiplayer host", safe_mode=True)
            self.assertIsNone(result.action)
            self.assertIn("Modo de segurança ativo", result.output)

    def test_multiplayer_parsing_rejects_bad_codes_and_cells(self):
        with tempfile.TemporaryDirectory() as directory:
            firebase = FakeFirebaseClient()
            app = self._make_app(directory, firebase, [])
            for text in (
                "multiplayer play",
                "multiplayer play abc 0",
                "multiplayer play abc 10",
                "multiplayer join a b",
                "multiplayer dance",
            ):
                result = app.engine.execute(text)
                self.assertIsNone(result.action, text)
                self.assertIn("Uso: multiplayer", result.output, text)


class FriendsTerminalTests(unittest.TestCase):
    def _make_app(self, directory, firebase, output, uid="firebase-uid-1"):
        app = TerminalApp(
            project_root=Path(directory),
            output_fn=output.append,
            firebase_client=firebase,
        )
        app.current_user_id = uid
        app.current_user_email = firebase.email
        return app

    def _run(self, app, text, username="admin"):
        result = app.engine.execute(text)
        app.perform_action(result, username)
        return result

    def test_empty_friends_list_says_so(self):
        with tempfile.TemporaryDirectory() as directory:
            output: List[str] = []
            firebase = FakeFirebaseClient()
            app = self._make_app(directory, firebase, output)
            self._run(app, "friends")
            self.assertTrue(any("Ainda não tens amigos" in line for line in output))

    def test_add_then_list_shows_the_pending_request(self):
        with tempfile.TemporaryDirectory() as directory:
            output: List[str] = []
            firebase = FakeFirebaseClient()
            app = self._make_app(directory, firebase, output)
            self._run(app, "friends add guest-uid-2")
            self.assertTrue(
                any("Pedido de amizade enviado" in line for line in output)
            )
            self.assertIn(
                "firebase-uid-1_guest-uid-2", firebase.friendships
            )
            # A pending request is not a friend yet.
            output.clear()
            self._run(app, "friends")
            self.assertTrue(any("Ainda não tens amigos" in line for line in output))

    def test_add_twice_is_refused(self):
        with tempfile.TemporaryDirectory() as directory:
            output: List[str] = []
            firebase = FakeFirebaseClient()
            app = self._make_app(directory, firebase, output)
            self._run(app, "friends add guest-uid-2")
            output.clear()
            self._run(app, "friends add guest-uid-2")
            self.assertTrue(any("Já existe" in line for line in output))
            self.assertEqual(len(firebase.friendships), 1)

    def test_add_by_nick_resolves_and_unknown_nick_is_honest(self):
        with tempfile.TemporaryDirectory() as directory:
            output: List[str] = []
            firebase = FakeFirebaseClient()
            firebase.nicks = {"maria": "guest-uid-2"}
            app = self._make_app(directory, firebase, output)
            self._run(app, "friends add @maria")
            self.assertTrue(
                any("Pedido de amizade enviado" in line for line in output)
            )
            self.assertIn(
                "firebase-uid-1_guest-uid-2", firebase.friendships
            )
            output.clear()
            self._run(app, "friends add @ninguem")
            self.assertTrue(
                any("Não encontrei ninguém" in line for line in output)
            )
            self.assertEqual(len(firebase.friendships), 1)

    def test_add_self_is_refused(self):
        with tempfile.TemporaryDirectory() as directory:
            output: List[str] = []
            firebase = FakeFirebaseClient()
            app = self._make_app(directory, firebase, output)
            self._run(app, "friends add firebase-uid-1")
            self.assertTrue(any("ti próprio" in line for line in output))
            self.assertEqual(firebase.friendships, {})

    def test_full_request_accept_flow_between_two_users(self):
        with tempfile.TemporaryDirectory() as directory:
            output: List[str] = []
            firebase = FakeFirebaseClient()
            host = self._make_app(directory, firebase, output)
            guest_output: List[str] = []
            guest = self._make_app(
                directory, firebase, guest_output, uid="guest-uid-2"
            )
            self._run(host, "friends add guest-uid-2")
            # The guest sees the incoming request.
            self._run(guest, "friends requests")
            self.assertTrue(
                any("cloud@example.com" in line for line in guest_output)
            )
            self.assertTrue(
                any("pedido pendente" in line for line in guest_output)
            )
            # The guest accepts; both sides now see each other.
            guest_output.clear()
            self._run(guest, "friends accept firebase-uid-1")
            self.assertTrue(any("São amigos agora" in line for line in guest_output))
            record = firebase.friendships["firebase-uid-1_guest-uid-2"]
            self.assertEqual(record["status"], "accepted")
            self.assertEqual(record["emailB"], "cloud@example.com")
            output.clear()
            self._run(host, "friends")
            self.assertTrue(any("guest-uid-2" in line for line in output))
            guest_output.clear()
            self._run(guest, "friends")
            # The line truncates long UIDs, so only the start shows.
            self.assertTrue(
                any("firebase-uid" in line for line in guest_output)
            )

    def test_decline_removes_the_request(self):
        with tempfile.TemporaryDirectory() as directory:
            output: List[str] = []
            firebase = FakeFirebaseClient()
            host = self._make_app(directory, firebase, output)
            guest_output: List[str] = []
            guest = self._make_app(
                directory, firebase, guest_output, uid="guest-uid-2"
            )
            self._run(host, "friends add guest-uid-2")
            self._run(guest, "friends decline firebase-uid-1")
            self.assertTrue(any("Pedido recusado" in line for line in guest_output))
            self.assertEqual(firebase.friendships, {})
            # Declining again reports that there is no request.
            guest_output.clear()
            self._run(guest, "friends decline firebase-uid-1")
            self.assertTrue(
                any("nenhum pedido" in line for line in guest_output)
            )

    def test_remove_friend(self):
        with tempfile.TemporaryDirectory() as directory:
            output: List[str] = []
            firebase = FakeFirebaseClient()
            host = self._make_app(directory, firebase, output)
            guest = self._make_app(
                directory, firebase, [], uid="guest-uid-2"
            )
            self._run(host, "friends add guest-uid-2")
            self._run(guest, "friends accept firebase-uid-1")
            output.clear()
            self._run(host, "friends remove guest-uid-2")
            self.assertTrue(any("Amigo removido" in line for line in output))
            self.assertEqual(firebase.friendships, {})
            # Removing again reports that there is no friend.
            output.clear()
            self._run(host, "friends remove guest-uid-2")
            self.assertTrue(
                any("não está na tua lista" in line for line in output)
            )

    def test_accept_without_a_request_reports_it(self):
        with tempfile.TemporaryDirectory() as directory:
            output: List[str] = []
            firebase = FakeFirebaseClient()
            app = self._make_app(directory, firebase, output)
            self._run(app, "friends accept guest-uid-2")
            self.assertTrue(any("nenhum pedido" in line for line in output))

    def test_friends_needs_a_firebase_session(self):
        with tempfile.TemporaryDirectory() as directory:
            output: List[str] = []
            firebase = FakeFirebaseClient()
            app = self._make_app(directory, firebase, output)
            app.current_user_id = ""
            self._run(app, "friends")
            self.assertTrue(
                any("sessão iniciada" in line for line in output)
            )

    def test_friends_is_blocked_in_safety_mode(self):
        with tempfile.TemporaryDirectory() as directory:
            firebase = FakeFirebaseClient()
            app = self._make_app(directory, firebase, [])
            result = app.engine.execute("friends", safe_mode=True)
            self.assertIsNone(result.action)
            self.assertIn("Modo de segurança ativo", result.output)


class ChatTerminalTests(unittest.TestCase):
    def _make_app(self, directory, firebase, output, uid="firebase-uid-1"):
        app = TerminalApp(
            project_root=Path(directory),
            output_fn=output.append,
            firebase_client=firebase,
        )
        app.current_user_id = uid
        app.current_user_email = firebase.email
        return app

    def _run(self, app, text, username="admin"):
        result = app.engine.execute(text)
        app.perform_action(result, username)
        return result

    def _make_friends(self, directory, firebase, host_output, guest_output):
        """Two apps (host + guest) with an accepted friendship."""
        host = self._make_app(directory, firebase, host_output)
        guest = self._make_app(
            directory, firebase, guest_output, uid="guest-uid-2"
        )
        self._run(host, "friends add guest-uid-2")
        self._run(guest, "friends accept firebase-uid-1")
        return host, guest

    def test_dm_send_and_read_between_friends(self):
        with tempfile.TemporaryDirectory() as directory:
            host_output: List[str] = []
            guest_output: List[str] = []
            firebase = FakeFirebaseClient()
            host, guest = self._make_friends(
                directory, firebase, host_output, guest_output
            )
            self._run(host, "chat guest-uid-2 Olá, tudo bem?")
            self.assertTrue(any("Mensagem enviada" in line for line in host_output))
            stored = firebase.realtime_database.store.get(
                "chat/dm/firebase-uid-1_guest-uid-2/messages"
            )
            self.assertIsNotNone(stored)
            self.assertEqual(len(stored), 1)
            message = next(iter(stored.values()))
            self.assertEqual(message["from"], "firebase-uid-1")
            self.assertEqual(message["text"], "Olá, tudo bem?")
            self.assertEqual(set(message), {"from", "text", "createdAt"})
            # The guest reads it, shown with the host's email.
            guest_output.clear()
            self._run(guest, "chat firebase-uid-1")
            self.assertTrue(
                any("Conversa com cloud@example.com" in line for line in guest_output)
            )
            self.assertTrue(
                any("cloud@example.com: Olá, tudo bem?" in line for line in guest_output)
            )
            # The host reads their own message back as "tu".
            host_output.clear()
            self._run(host, "chat guest-uid-2")
            self.assertTrue(
                any("tu: Olá, tudo bem?" in line for line in host_output)
            )

    def test_dm_messages_arrive_oldest_first(self):
        with tempfile.TemporaryDirectory() as directory:
            host_output: List[str] = []
            guest_output: List[str] = []
            firebase = FakeFirebaseClient()
            host, guest = self._make_friends(
                directory, firebase, host_output, guest_output
            )
            self._run(host, "chat guest-uid-2 primeira")
            self._run(guest, "chat firebase-uid-1 segunda")
            self._run(host, "chat guest-uid-2 terceira")
            guest_output.clear()
            self._run(guest, "chat firebase-uid-1")
            joined = "\n".join(guest_output)
            self.assertLess(joined.index("primeira"), joined.index("segunda"))
            self.assertLess(joined.index("segunda"), joined.index("terceira"))

    def test_dm_without_an_accepted_friendship_is_refused(self):
        with tempfile.TemporaryDirectory() as directory:
            output: List[str] = []
            firebase = FakeFirebaseClient()
            app = self._make_app(directory, firebase, output)
            self._run(app, "chat guest-uid-2 olá")
            self.assertTrue(
                any("Só podes conversar com amigos" in line for line in output)
            )
            self.assertEqual(firebase.realtime_database.store, {})
            # A pending request is not enough either.
            self._run(app, "friends add guest-uid-2")
            output.clear()
            self._run(app, "chat guest-uid-2 olá")
            self.assertTrue(
                any("Só podes conversar com amigos" in line for line in output)
            )

    def test_general_channel_is_open_to_any_signed_in_user(self):
        with tempfile.TemporaryDirectory() as directory:
            host_output: List[str] = []
            guest_output: List[str] = []
            firebase = FakeFirebaseClient()
            host = self._make_app(directory, firebase, host_output)
            guest = self._make_app(
                directory, firebase, guest_output, uid="guest-uid-2"
            )
            self._run(host, "chat geral Olá a todos!")
            self.assertTrue(any("Mensagem enviada" in line for line in host_output))
            stored = firebase.realtime_database.store.get(
                "chat/general/messages"
            )
            self.assertEqual(len(stored), 1)
            # No friendship needed: the guest reads it.
            self._run(guest, "chat geral")
            self.assertTrue(any("Canal geral:" in line for line in guest_output))
            self.assertTrue(
                any("Olá a todos!" in line for line in guest_output)
            )

    def test_reading_an_empty_conversation_says_so(self):
        with tempfile.TemporaryDirectory() as directory:
            host_output: List[str] = []
            guest_output: List[str] = []
            firebase = FakeFirebaseClient()
            host, _guest = self._make_friends(
                directory, firebase, host_output, guest_output
            )
            self._run(host, "chat guest-uid-2")
            self.assertTrue(
                any("Ainda não há mensagens" in line for line in host_output)
            )
            host_output.clear()
            self._run(host, "chat geral")
            self.assertTrue(
                any("Ainda não há mensagens" in line for line in host_output)
            )

    def test_chat_needs_a_firebase_session(self):
        with tempfile.TemporaryDirectory() as directory:
            output: List[str] = []
            firebase = FakeFirebaseClient()
            app = self._make_app(directory, firebase, output)
            app.current_user_id = ""
            self._run(app, "chat geral")
            self.assertTrue(
                any("sessão iniciada" in line for line in output)
            )

    def test_chat_unconfigured_database_reports_it_instead_of_crashing(self):
        with tempfile.TemporaryDirectory() as directory:
            output: List[str] = []
            firebase = FakeFirebaseClient()
            firebase.realtime_configured = False
            app = self._make_app(directory, firebase, output)
            self._run(app, "chat geral olá")
            self.assertTrue(
                any("não está configurada" in line for line in output)
            )
            self.assertEqual(firebase.realtime_database.store, {})

    def test_chat_is_blocked_in_safety_mode(self):
        with tempfile.TemporaryDirectory() as directory:
            firebase = FakeFirebaseClient()
            app = self._make_app(directory, firebase, [])
            result = app.engine.execute("chat geral", safe_mode=True)
            self.assertIsNone(result.action)
            self.assertIn("Modo de segurança ativo", result.output)
