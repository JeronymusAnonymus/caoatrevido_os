"""Adversarial C_A Shield tests: simulate an attacker, not happy paths.

These tests attack the security model directly: a revoked device, a
tampered local database, a changed device ID and brute-force logins.
There is no activation-token system any more, so there is nothing to
steal, forge or tamper with on that front — the tests also prove the
token code is gone. Every test here must fail if the protection can be
bypassed by editing local files.
"""

import re
import sqlite3
import tempfile
import unittest
from pathlib import Path
from typing import Any, Dict, List, Optional

from caoatrevido_os.cli import TerminalApp
from caoatrevido_os.firebase_client import FirebaseClient, FirebaseError
from caoatrevido_os.storage import LocalStore

OS_ROOT = Path(__file__).resolve().parents[1]
REPO_ROOT = Path(__file__).resolve().parents[2]
PACKAGE_ROOT = OS_ROOT / "caoatrevido_os"


class FakeShieldClient:
    """A Firebase client stand-in with a controllable device record."""

    is_authenticated = True
    email = "cloud@example.com"
    local_id = "firebase-uid-1"

    def __init__(self) -> None:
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

    def test_server_record_decides_activation_not_the_local_flag(self):
        # The server record is the only authority: a record that says
        # the device is activated activates it even when the local flag
        # is off, and a revoked record refuses it even when the local
        # flag was flipped on. There is no token gate any more.
        with tempfile.TemporaryDirectory() as temporary_directory:
            firebase = FakeShieldClient()
            firebase.device_record = {"activated": True, "revoked": False}
            app = TerminalApp(
                project_root=Path(temporary_directory),
                output_fn=lambda _message: None,
                firebase_client=firebase,
            )
            self.assertFalse(app.store.is_activated())

            app._activate_if_needed()

            self.assertTrue(app.store.is_activated())
        with tempfile.TemporaryDirectory() as temporary_directory:
            firebase = FakeShieldClient()
            firebase.device_record = {"activated": True, "revoked": True}
            app = TerminalApp(
                project_root=Path(temporary_directory),
                output_fn=lambda _message: None,
                firebase_client=firebase,
            )
            app.store.activate()  # attacker flips activated=1 in SQLite

            with self.assertRaises(FirebaseError):
                app._activate_if_needed()

    def test_login_works_with_no_tokens_at_all(self):
        # Signing in needs only Firebase Auth plus the C_A Shield device
        # record: no token file, no token prompts, no token document.
        with tempfile.TemporaryDirectory() as temporary_directory:
            firebase = FakeShieldClient()
            firebase.device_record = None  # brand-new device, no record yet
            inputs = iter(["1", "cloud@example.com"])
            passwords = iter(["cloud-password"])
            output = []
            app = _make_app(
                temporary_directory, firebase, inputs, passwords, output
            )
            app.store.create_account("admin", "correct-horse")

            self.assertEqual(app._login(), "firebase-uid-1")
            self.assertTrue(app.store.is_activated())
            self.assertEqual(len(firebase.upserted_devices), 1)
            self.assertTrue(firebase.upserted_devices[0]["activated"])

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

    def test_changed_device_id_registers_as_a_new_device(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            db_path = root / "data" / "caoatrevido.db"
            firebase = FakeShieldClient()
            firebase.device_record = None
            inputs = iter(["1", "cloud@example.com"])
            passwords = iter(["cloud-password"])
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
            # it did not inherit the old device's activation: a new
            # device record was created and activated on sign-in, with
            # no token prompts at all.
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
    def test_rules_deny_cross_user_device_access_and_mention_no_tokens(self):
        rules = (REPO_ROOT / "site" / "firestore.rules").read_text(encoding="utf-8")
        # Devices may only be read/written by the user who owns them.
        self.assertIn("match /users/{userId}", rules)
        self.assertIn("match /devices/{deviceId}", rules)
        self.assertIn("request.auth.uid == userId", rules)
        self.assertNotIn("allow read: if request.auth != null;", rules)
        # The token document is gone: no rule may mention it at all.
        self.assertNotIn("systemConfig", rules)
        self.assertNotIn("accessKeys", rules)
        self.assertNotIn("OPERATOR_FIREBASE_UID", rules)


class PremiumAndLinkedAccountsRulesTests(unittest.TestCase):
    def test_premium_is_admin_only_and_admin_is_premium_plus(self):
        rules = (REPO_ROOT / "site" / "firestore.rules").read_text(encoding="utf-8")
        # Premium grants live in their own collection, readable by the
        # owner or the admin, writable only by the admin.
        self.assertIn("match /premium/{userId}", rules)
        self.assertIn("function isAdmin()", rules)
        self.assertIn("allow create, update: if isAdmin() && validPremiumGrant();", rules)
        self.assertIn("allow delete: if isAdmin();", rules)
        # No rule lets a user write premium for themselves.
        self.assertNotIn("allow write: if isOwner(userId);", rules.split("match /premium/")[1])
        # The admin holds the highest elevation: Premium Plus,
        # expressed by computedTier() (the old isPremiumPlus helper
        # was dead code once computedTier landed; the console
        # flagged it as an unused function on 12 Dec 2026, so it
        # was removed and must not come back).
        self.assertIn("function computedTier()", rules)
        self.assertIn("request.auth.uid == adminUid()", rules)
        self.assertNotIn("function isPremiumPlus", rules)
        # Grants are field-validated: only the fixed levels, a boolean
        # flag and a timestamp.
        self.assertIn("data.level in ['starter', 'premium', 'plus']", rules)
        self.assertIn("data.active is bool", rules)
        self.assertIn("data.grantedAt is timestamp", rules)
        # The admin UID is filled in (a 28-character Firebase UID),
        # not left as a placeholder.
        self.assertNotIn("ADMIN_UID", rules)
        self.assertNotIn("PASTE_YOUR", rules)
        self.assertNotIn("REPLACE", rules)
        self.assertRegex(rules, r"return '[A-Za-z0-9]{28}';")

    def test_linked_accounts_are_validated_and_owner_only(self):
        rules = (REPO_ROOT / "site" / "firestore.rules").read_text(encoding="utf-8")
        self.assertIn("match /linkedAccounts/{provider}", rules)
        self.assertIn("provider in ['usc', 'pixlet']", rules)
        # Only the validated shape may be written: fixed keys, the
        # verified flag must be a boolean, names match the USC format.
        self.assertIn("hasOnly(['uid', 'email', 'minecraftName', 'points', 'premiumUntil', 'verified', 'linkedAt'])", rules)
        self.assertIn("data.verified is bool", rules)
        self.assertIn("data.minecraftName.matches('^[A-Za-z0-9_]{3,16}$')", rules)
        self.assertIn("data.linkedAt is timestamp", rules)
        # Linked accounts are still owner-only: no cross-user access.
        linked = rules.split("match /linkedAccounts/")[1]
        self.assertIn("isOwner(userId)", linked)
        self.assertNotIn("allow read: if request.auth != null;", linked)

    def test_no_premium_flag_is_read_from_the_user_document(self):
        # Premium is enforced from premium/{uid} (admin-written) and
        # the admin UID, never from a field the user can write in
        # their own users/{uid} document.
        rules = (REPO_ROOT / "site" / "firestore.rules").read_text(encoding="utf-8")
        self.assertIn("premium/{userId}", rules)
        self.assertNotIn("users/{userId}.data.premium", rules)
        self.assertNotIn("resource.data.premium", rules)

    def test_profile_tier_must_match_the_real_tier(self):
        rules = (REPO_ROOT / "site" / "firestore.rules").read_text(encoding="utf-8")
        # The profile lives under the user's own area, validated by
        # validProfile(), and the tier must be the writer's real
        # tier — computed from the verified links and the admin
        # grant — so nobody can write themselves a fake premium tier.
        # users/{uid}/profile/main — the old /profile path named
        # a collection, not a document, so saves always failed.
        self.assertIn("match /profile/main", rules)
        self.assertNotIn("match /profile {", rules)
        self.assertIn("function validProfile()", rules)
        # The profile carries the @nick ('' until claimed).
        self.assertIn("'tier', 'nick'", rules)
        self.assertIn(
            "data.nick == '' || data.nick.matches('^[a-z0-9_]{3,20}$')",
            rules,
        )
        self.assertIn("function computedTier()", rules)
        self.assertIn("data.tier == computedTier()", rules)
        self.assertIn("function isVerifiedLink(provider)", rules)
        self.assertIn("function activeGrantLevel()", rules)
        # The computed tier follows the same rules as the OS and the
        # site: admin or plus grant is Plus, premium grant or two
        # verified links is Premium, starter grant or one link is
        # Starter, the rest is free.
        self.assertIn("request.auth.uid == adminUid()", rules)
        self.assertIn("level == 'plus'", rules)
        self.assertIn("level == 'premium'", rules)
        self.assertIn("verified >= 2", rules)
        self.assertIn("level == 'starter'", rules)
        self.assertIn("verified == 1", rules)
        # Firestore rules functions have no if statements (let +
        # single return with ternaries only); the console rejects
        # the whole file when one appears (found 12 Dec 2026, the
        # first computedTier draft used if/return chains).
        self.assertIsNone(
            re.search(r"^\s*if\s*\(", rules, re.M),
            "firestore.rules must not contain if statements",
        )
        # Any signed-in user may read a profile (friends see each
        # other's names and colors); only the owner writes it.
        block = re.search(
            r"match /profile/main \{(.*?)\n      \}", rules, re.S
        )
        self.assertIsNotNone(block, "profile rule block not found")
        self.assertIn("allow read: if isSignedIn();", block.group(1))
        self.assertNotIn(
            "allow read: if isOwner(userId);", block.group(1)
        )

    def test_friendships_get_allows_missing_document_and_nicks(self):
        rules = (REPO_ROOT / "site" / "firestore.rules").read_text(encoding="utf-8")
        # Adding friends pre-checks existence with a get on both
        # directions; a missing document must not be denied by
        # dereferencing resource.data (the 14 Dec 2026 bug).
        friends = rules.split("match /friendships/{friendshipId}")[1]
        friends = friends[: friends.index("\n    // The @nick registry")]
        self.assertIn("allow get: if isSignedIn()", friends)
        self.assertIn("resource == null", friends)
        self.assertIn("allow list: if isSignedIn()", friends)
        self.assertNotIn("allow read:", friends)
        self.assertNotIn("isAdmin()", friends)
        # The @nick registry: claim is create-only naming your
        # own UID, no update (a taken nick cannot be stolen),
        # delete only your own, read for any signed-in user.
        self.assertIn("match /nicks/{nick}", rules)
        nicks = rules.split("match /nicks/{nick}")[1]
        self.assertIn("allow get, list: if isSignedIn();", nicks)
        self.assertIn("nick.matches('^[a-z0-9_]{3,20}$')", nicks)
        self.assertIn(
            "request.resource.data.uid == request.auth.uid", nicks
        )
        self.assertIn("resource.data.uid == request.auth.uid", nicks)
        self.assertNotIn("allow update", nicks)
        self.assertNotIn("allow write", nicks)


class WikiReportsRulesTests(unittest.TestCase):
    def test_reports_are_owner_written_validated_and_admin_readable(self):
        rules = (REPO_ROOT / "site" / "firestore.rules").read_text(encoding="utf-8")
        self.assertIn("match /reports/{reportId}", rules)
        self.assertIn("function validReport()", rules)
        # Only the validated shape may be written: fixed keys, the
        # message is 10–1000 characters, the page id and a timestamp.
        self.assertIn(
            "hasOnly(['pageId', 'message', 'email', 'createdAt'])", rules
        )
        self.assertIn("data.message.size() >= 10", rules)
        self.assertIn("data.message.size() <= 1000", rules)
        self.assertIn("data.pageId is string", rules)
        self.assertIn("data.createdAt is timestamp", rules)
        # Only the reports match block: later blocks (access log,
        # login approvals, installs) have their own update rules.
        reports = rules.split("match /reports/{reportId}")[1].split("}")[0]
        # The owner writes their own reports; the admin reads every
        # user's reports for the admin view. Nobody else can read
        # another user's reports, and reports are never updated.
        self.assertIn("allow create: if isOwner(userId) && validReport();", reports)
        self.assertIn("allow read: if isOwner(userId) || isAdmin();", reports)
        self.assertIn("allow delete: if isOwner(userId);", reports)
        self.assertNotIn("allow update", reports)
        self.assertNotIn("allow read: if request.auth != null;", reports)
        # The header says this revision still needs republishing
        # in the Console, and the reports section says the index
        # is a one-time console step.
        self.assertIn("still needs republishing", rules)
        self.assertIn("collection-group index", rules)


class PendingInstallRulesTests(unittest.TestCase):
    def test_pending_installs_are_owner_only_and_validated(self):
        rules = (REPO_ROOT / "site" / "firestore.rules").read_text(encoding="utf-8")
        self.assertIn("match /pendingInstalls/{appId}", rules)
        self.assertIn("function validPendingInstall()", rules)
        # Only the validated shape may be written: fixed keys, the
        # app id is one of the 19 published store apps, the status is
        # pending or failed, and the request carries a timestamp.
        self.assertIn(
            "hasOnly(['appId', 'requestedAt', 'status', 'error', 'failedAt', 'targetDeviceId'])",
            rules,
        )
        self.assertIn("data.status in ['pending', 'failed']", rules)
        self.assertIn("data.requestedAt is timestamp", rules)
        self.assertIn("'codepode', 'calculator', 'games'", rules)
        # targetDeviceId is optional: missing means any device,
        # present means only that device (1-128 characters).
        self.assertIn("targetDeviceId", rules)
        self.assertIn(
            "(!('targetDeviceId' in data) || (data.targetDeviceId is string",
            rules,
        )
        pending = rules.split("match /pendingInstalls/{appId}")[1].split(
            "match /premium/"
        )[0]
        # The owner reads and writes their own queue; the admin has
        # no read here (there is no admin view for install queues).
        self.assertIn("allow read: if isOwner(userId);", pending)
        self.assertIn(
            "allow create, update: if isOwner(userId) && validPendingInstall();",
            pending,
        )
        self.assertIn("allow delete: if isOwner(userId);", pending)
        self.assertNotIn("isAdmin", pending)
        self.assertNotIn("allow read: if request.auth != null;", pending)


class TokenRemovalTests(unittest.TestCase):
    def test_no_code_path_references_the_token_system(self):
        # The package and the entry point must not reference the removed
        # system anywhere: no access_keys module, no token document.
        # (Docs that explain the removal are allowed to say "tokens",
        # but code must not reference them.)
        for path in sorted(PACKAGE_ROOT.rglob("*.py")):
            if path.name == "security_audit.py":
                # The audit is the checker: its own strings are the
                # patterns it searches for, not part of the token system.
                continue
            text = path.read_text(encoding="utf-8")
            self.assertNotIn("access_keys", text, path.name)
            self.assertNotIn("systemConfig/accessKeys", text, path.name)
        entry = (OS_ROOT / "main.py").read_text(encoding="utf-8")
        self.assertNotIn("access_keys", entry)
        self.assertNotIn("provision", entry)
        self.assertFalse((PACKAGE_ROOT / "access_keys.py").exists())

    def test_token_methods_are_gone_from_the_app_and_the_client(self):
        self.assertFalse(hasattr(TerminalApp, "collect_access_keys"))
        self.assertFalse(hasattr(TerminalApp, "verify_access_keys"))
        self.assertFalse(hasattr(TerminalApp, "provision_global_access_keys"))
        self.assertFalse(hasattr(FirebaseClient, "upload_access_keys"))
        self.assertFalse(hasattr(FirebaseClient, "download_access_keys"))

    def test_device_registers_and_activates_via_the_server_record(self):
        # End to end for the new model: sign in, the device record says
        # activated, the device registers activated on the server.
        with tempfile.TemporaryDirectory() as temporary_directory:
            firebase = FakeShieldClient()
            firebase.device_record = {"activated": True, "revoked": False}
            inputs = iter(["1", "cloud@example.com"])
            app = _make_app(
                temporary_directory,
                firebase,
                inputs,
                iter(["cloud-password"]),
            )
            app.store.create_account("admin", "correct-horse")

            self.assertEqual(app._login(), "firebase-uid-1")
            self.assertTrue(app.store.is_activated())
            self.assertEqual(len(firebase.upserted_devices), 1)
            self.assertTrue(firebase.upserted_devices[0]["activated"])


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
