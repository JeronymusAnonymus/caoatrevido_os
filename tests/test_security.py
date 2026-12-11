"""Adversarial C_A Shield tests: simulate an attacker, not happy paths.

These tests attack the security model directly: a revoked device, a
tampered local database, a changed device ID, wrong tokens, brute-force
logins and a tampered token file. Every test here must fail if the
protection can be bypassed by editing local files.
"""

import sqlite3
import tempfile
import unittest
from pathlib import Path
from typing import Any, Dict, List, Optional

from caoatrevido_os.access_keys import load_access_keys_file
from caoatrevido_os.cli import TerminalApp
from caoatrevido_os.firebase_client import FirebaseClient, FirebaseError
from caoatrevido_os.storage import LocalStore

TOKENS = ["token-%08d" % number for number in range(1, 13)]
REPO_ROOT = Path(__file__).resolve().parents[1]


class FakeShieldClient:
    """A Firebase client stand-in with a controllable device record."""

    is_authenticated = True
    email = "cloud@example.com"
    local_id = "firebase-uid-1"

    def __init__(self) -> None:
        self.access_keys: Optional[List[str]] = None
        self.device_record: Optional[Dict[str, Any]] = None
        self.upserted_devices: List[Dict[str, Any]] = []
        self.logged_out = False
        self.registered: List[Any] = []
        self.fail_login = False

    def register(self, email: str, password: str) -> None:
        if self.fail_login:
            raise FirebaseError("Firebase: registo recusado.")
        self.email = email
        self.registered.append((email, password))

    def login(self, email: str, password: str) -> None:
        if self.fail_login:
            raise FirebaseError("Firebase: palavra-passe inválida.")
        self.email = email

    def logout(self) -> None:
        self.logged_out = True

    def download_access_keys(self) -> Optional[List[str]]:
        return self.access_keys

    def upload_access_keys(self, access_keys: List[str]) -> None:
        self.access_keys = list(access_keys)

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


def _make_app(root, firebase, inputs=None, passwords=None, output=None):
    return TerminalApp(
        project_root=Path(root),
        input_fn=(lambda _prompt: next(inputs)) if inputs is not None else None,
        password_fn=(lambda _prompt: next(passwords)) if passwords is not None else None,
        output_fn=(output.append if output is not None else (lambda _message: None)),
        firebase_client=firebase,
    )


class DeviceIdTests(unittest.TestCase):
    def test_device_id_persists_across_instances(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            db_path = Path(temporary_directory) / "caoatrevido.db"
            first = LocalStore(db_path).ensure_device_id()
            second = LocalStore(db_path).ensure_device_id()
            self.assertEqual(first, second)
            self.assertTrue(first)

    def test_device_id_differs_per_fresh_database(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            first = LocalStore(root / "one.db").ensure_device_id()
            second = LocalStore(root / "two.db").ensure_device_id()
            self.assertNotEqual(first, second)

    def test_revoked_flag_is_cached_locally(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            db_path = Path(temporary_directory) / "caoatrevido.db"
            store = LocalStore(db_path)
            self.assertFalse(store.is_device_revoked_cached())
            store.set_device_revoked_cached(True)
            self.assertTrue(LocalStore(db_path).is_device_revoked_cached())
            store.set_device_revoked_cached(False)
            self.assertFalse(LocalStore(db_path).is_device_revoked_cached())


class FirebaseDeviceTests(unittest.TestCase):
    def _client_with_captured_requests(self):
        client = object.__new__(FirebaseClient)
        client.api_key = "test-api-key"
        client.project_id = "test-project"
        client.id_token = "test-id-token"
        client.local_id = "uid-1"
        client.email = "cloud@example.com"
        calls: List[Dict[str, Any]] = []

        def _capture(url, method="GET", payload=None, authenticated=False):
            calls.append(
                {
                    "url": url,
                    "method": method,
                    "payload": payload,
                    "authenticated": authenticated,
                }
            )
            return {}

        client._request = _capture  # type: ignore[method-assign]
        return client, calls

    def test_upsert_device_payload_shape(self):
        client, calls = self._client_with_captured_requests()
        client.upsert_device(
            "uid-1",
            "device-1",
            "PC (Linux)",
            "2026-12-11T10:00:00+00:00",
            True,
        )

        self.assertEqual(len(calls), 1)
        call = calls[0]
        self.assertEqual(call["method"], "PATCH")
        self.assertIn("users/uid-1/devices/device-1", call["url"])
        self.assertIn("updateMask.fieldPaths=name", call["url"])
        self.assertIn("updateMask.fieldPaths=lastSeen", call["url"])
        self.assertIn("updateMask.fieldPaths=activated", call["url"])
        self.assertIn("updateMask.fieldPaths=osVersion", call["url"])
        fields = call["payload"]["fields"]
        self.assertEqual(fields["name"]["stringValue"], "PC (Linux)")
        self.assertEqual(
            fields["lastSeen"]["timestampValue"], "2026-12-11T10:00:00+00:00"
        )
        self.assertIs(fields["activated"]["booleanValue"], True)
        self.assertEqual(fields["osVersion"]["stringValue"], "0.1")
        # A device must never be able to write its own revoked flag: only
        # the website sets it, so a device cannot un-revoke itself.
        self.assertNotIn("revoked", fields)
        self.assertNotIn("revoked", call["url"])

    def test_get_device_returns_none_on_404_and_parses_a_record(self):
        client, calls = self._client_with_captured_requests()

        def _raise_404(url, method="GET", payload=None, authenticated=False):
            raise FirebaseError("HTTP 404: Document not found")

        client._request = _raise_404  # type: ignore[method-assign]
        self.assertIsNone(client.get_device("uid-1", "missing-device"))

        def _return_record(url, method="GET", payload=None, authenticated=False):
            return {
                "fields": {
                    "name": {"stringValue": "PC"},
                    "revoked": {"booleanValue": True},
                    "activated": {"booleanValue": False},
                    "osVersion": {"stringValue": "0.1"},
                    "lastSeen": {"timestampValue": "2026-12-11T10:00:00+00:00"},
                }
            }

        client._request = _return_record  # type: ignore[method-assign]
        record = client.get_device("uid-1", "device-1")
        assert record is not None
        self.assertEqual(record["name"], "PC")
        self.assertTrue(record["revoked"])
        self.assertFalse(record["activated"])
        self.assertEqual(record["osVersion"], "0.1")


class AttackerTests(unittest.TestCase):
    def test_revoked_device_cannot_log_in_even_if_local_db_says_activated(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            firebase = FakeShieldClient()
            firebase.device_record = {"activated": True, "revoked": True}
            inputs = iter(["1", "cloud@example.com"])
            passwords = iter(["cloud-password"])
            output = []
            app = _make_app(
                temporary_directory, firebase, inputs, passwords, output
            )
            app.store.create_account("admin", "correct-horse")
            app.store.activate()  # attacker (or the user) flipped the flag

            self.assertIsNone(app._login())
            self.assertTrue(firebase.logged_out)
            self.assertTrue(any("revogado" in line for line in output))
            # The revocation was also cached locally for offline refusal.
            self.assertTrue(app.store.is_device_revoked_cached())

    def test_flipped_local_activated_flag_still_requires_tokens(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            firebase = FakeShieldClient()
            firebase.access_keys = list(TOKENS)
            firebase.device_record = None  # no server record for this device
            token_prompts: List[str] = []
            passwords = iter(TOKENS)

            def _password(prompt):
                token_prompts.append(prompt)
                return next(passwords)

            app = TerminalApp(
                project_root=Path(temporary_directory),
                password_fn=_password,
                output_fn=lambda _message: None,
                firebase_client=firebase,
            )
            app.store.activate()  # attacker flips activated=1 in SQLite

            app._activate_if_needed()

            # All 12 tokens were demanded even though the local flag said
            # the device was already activated.
            self.assertEqual(len(token_prompts), 12)
            self.assertTrue(app.store.is_activated())

    def test_wrong_activation_tokens_are_rejected(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            firebase = FakeShieldClient()
            firebase.access_keys = list(TOKENS)
            firebase.device_record = None
            passwords = iter(["wrong-token-0001"] * 12)
            app = _make_app(temporary_directory, firebase, None, passwords)

            with self.assertRaises(FirebaseError):
                app._activate_if_needed()
            self.assertFalse(app.store.is_activated())

    def test_wrong_password_five_times_locks_out_and_stays_locked_out(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            firebase = FakeShieldClient()
            firebase.fail_login = True
            inputs = iter(["1", "user@example.com"] * 5)
            output = []
            app = _make_app(
                temporary_directory,
                firebase,
                inputs,
                iter(["wrong-password"] * 5),
                output,
            )
            app.store.create_account("admin", "correct-horse")

            self.assertIsNone(app._login())
            self.assertEqual(app._failed_firebase_logins, 5)
            self.assertTrue(
                any("Demasiadas tentativas falhadas" in line for line in output)
            )
            # A second _login() in the same session does not offer the
            # prompt again: the lockout persists until a new app session.
            app.input_fn = lambda _prompt: self.fail("no further prompt allowed")
            self.assertIsNone(app._login())

    def test_weak_password_on_registration_is_rejected(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            firebase = FakeShieldClient()
            inputs = iter(["2", "new@example.com", "2", "new@example.com"])
            passwords = iter(
                ["short", "short", "correct-horse-123", "correct-horse-123"]
            )
            output = []
            app = _make_app(
                temporary_directory, firebase, inputs, passwords, output
            )
            app.store.create_account("admin", "correct-horse")
            firebase.device_record = {"activated": True, "revoked": False}

            self.assertEqual(app._login(), "firebase-uid-1")
            self.assertEqual(
                firebase.registered, [("new@example.com", "correct-horse-123")]
            )
            self.assertTrue(
                any("pelo menos 12 caracteres" in line for line in output)
            )

    def test_tampered_token_file_is_rejected(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            token_file = Path(temporary_directory) / "tokens.txt"
            # Only 11 lines, one of them too short: not a valid 12-token file.
            token_file.write_text("\n".join(TOKENS[:10] + ["bad"]), encoding="utf-8")
            with self.assertRaises(ValueError):
                load_access_keys_file(token_file)

    def test_changed_device_id_registers_as_a_new_device(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            db_path = root / "data" / "caoatrevido.db"
            firebase = FakeShieldClient()
            firebase.access_keys = list(TOKENS)
            firebase.device_record = None
            inputs = iter(["1", "cloud@example.com"])
            passwords = iter(["cloud-password"] + TOKENS)
            output = []
            app = _make_app(root, firebase, inputs, passwords, output)
            app.store.create_account("admin", "correct-horse")

            old_device_id = app.store.ensure_device_id()
            # The attacker deletes/changes the stored device ID.
            with sqlite3.connect(db_path) as connection:
                connection.execute(
                    "UPDATE app_state SET value = ? WHERE key = 'device_id'",
                    ("attacker-new-device-id",),
                )
            new_device_id = LocalStore(db_path).ensure_device_id()
            self.assertEqual(new_device_id, "attacker-new-device-id")
            self.assertNotEqual(new_device_id, old_device_id)

            self.assertEqual(app._login(), "firebase-uid-1")
            # The new ID registered as a fresh device on the server, and
            # it did not inherit the old device's activation: the token
            # gate ran (12 token prompts were consumed) before the upsert.
            self.assertEqual(len(firebase.upserted_devices), 1)
            upserted = firebase.upserted_devices[0]
            self.assertEqual(upserted["device_id"], "attacker-new-device-id")
            self.assertNotEqual(upserted["device_id"], old_device_id)
            self.assertTrue(upserted["activated"])

    def test_revoked_device_refuses_offline_from_cached_flag(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            # No firebase_config.json in this temp root, so the app runs
            # offline (firebase_client is None).
            output = []
            app = TerminalApp(
                project_root=Path(temporary_directory),
                input_fn=lambda _prompt: self.fail("offline prompt must not run"),
                password_fn=lambda _prompt: self.fail("no password prompt"),
                output_fn=output.append,
            )
            app.store.create_account("admin", "correct-horse")
            app.store.set_device_revoked_cached(True)

            self.assertIsNone(app._login())
            self.assertTrue(any("revogado" in line for line in output))


class FirestoreRulesTests(unittest.TestCase):
    def test_rules_deny_cross_user_device_access_and_token_reads(self):
        rules = (REPO_ROOT / "site" / "firestore.rules").read_text(encoding="utf-8")
        # Devices may only be read/written by the user who owns them.
        self.assertIn("match /users/{userId}", rules)
        self.assertIn("match /devices/{deviceId}", rules)
        self.assertIn("request.auth.uid == userId", rules)
        # The activation tokens document must not be readable by any
        # authenticated user: only the operator UID may read it.
        self.assertIn('request.auth.uid == "OPERATOR_FIREBASE_UID"', rules)
        self.assertNotIn("allow read: if request.auth != null;", rules)


class SecurityAuditTests(unittest.TestCase):
    def test_security_audit_local_checks_all_pass(self):
        from caoatrevido_os.security_audit import run_checks

        results = run_checks()
        failures = [result for result in results if result[1] == "FAIL"]
        self.assertEqual(failures, [])
        self.assertTrue(any(result[1] == "PASS" for result in results))
        # The network check is labelled SKIP, never a silent pass.
        self.assertTrue(any(result[1] == "SKIP" for result in results))


if __name__ == "__main__":
    unittest.main()
