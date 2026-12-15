from io import BytesIO
import json
import tempfile
import unittest
import urllib.error
from pathlib import Path
from unittest.mock import patch

from caoatrevido_os.firebase_client import FirebaseClient, FirebaseError
from caoatrevido_os.realtime import RTDBError


class FakeResponse:
    def __init__(self, body):
        self.body = body

    def __enter__(self):
        return self

    def __exit__(self, _exc_type, _exc_value, _traceback):
        del _exc_type, _exc_value, _traceback
        return False

    def read(self, _size=-1):
        del _size
        return self.body


class FirebaseClientTests(unittest.TestCase):
    def make_client(self, directory):
        config_path = Path(directory) / "firebase_config.json"
        config_path.write_text(
            json.dumps({"apiKey": "public-key", "projectId": "test-project"}),
            encoding="utf-8",
        )
        return FirebaseClient(config_path)

    def test_repository_bundles_firebase_web_config(self):
        config_path = Path(__file__).resolve().parents[1] / "firebase_config.json"

        client = FirebaseClient(config_path)

        self.assertTrue(client.api_key)
        self.assertTrue(client.project_id)

    @patch("urllib.request.urlopen")
    def test_login_posts_credentials_to_firebase_auth(self, urlopen):
        urlopen.return_value = FakeResponse(
            b'{"idToken":"test-token","localId":"user-1","email":"a@example.com"}'
        )
        with tempfile.TemporaryDirectory() as temporary_directory:
            client = self.make_client(temporary_directory)

            client.login("a@example.com", "passphrase")

            request = urlopen.call_args.args[0]
            body = json.loads(request.data.decode("utf-8"))
            self.assertIn("accounts:signInWithPassword", request.full_url)
            self.assertIn("key=public-key", request.full_url)
            self.assertEqual(body["email"], "a@example.com")
            self.assertTrue(client.is_authenticated)
            self.assertEqual(client.local_id, "user-1")

    @patch("urllib.request.urlopen")
    def test_firestore_document_is_scoped_to_uid_and_carries_only_snapshot(self, urlopen):
        urlopen.return_value = FakeResponse(b"{}")
        with tempfile.TemporaryDirectory() as temporary_directory:
            client = self.make_client(temporary_directory)
            client.id_token = "test-token"
            client.local_id = "uid-private"
            client.upload_snapshot({"version": 1, "note": "hello", "history": []})

            request = urlopen.call_args.args[0]
            document = json.loads(request.data.decode("utf-8"))
            snapshot = json.loads(document["fields"]["payload"]["stringValue"])
            self.assertEqual(request.get_method(), "PATCH")
            self.assertIn("/users/uid-private/sync/state", request.full_url)
            self.assertEqual(request.get_header("Authorization"), "Bearer test-token")
            self.assertEqual(snapshot, {"version": 1, "note": "hello", "history": []})

    @patch("urllib.request.urlopen")
    def test_firestore_permission_error_has_wiki_id(self, urlopen):
        # A 403 from Firestore carries the permission-denied wiki ID,
        # whatever document was requested (there is no token document
        # any more, so this uses the device document URL).
        urlopen.side_effect = urllib.error.HTTPError(
            "https://firestore.googleapis.com/v1/projects/test-project/"
            "databases/(default)/documents/users/user-1/devices/device-1",
            403,
            "PERMISSION_DENIED",
            {},
            BytesIO(b'{"error":{"message":"PERMISSION_DENIED"}}'),
        )
        with tempfile.TemporaryDirectory() as temporary_directory:
            client = self.make_client(temporary_directory)
            client.id_token = "test-token"
            client.local_id = "user-1"

            with self.assertRaises(FirebaseError) as error:
                client.get_device("user-1", "device-1")

            self.assertIn("CAO26x00002", str(error.exception))

    def test_client_has_no_activation_token_methods(self):
        # The 12-token system was removed: the client must not offer any
        # way to upload or download activation tokens.
        with tempfile.TemporaryDirectory() as temporary_directory:
            client = self.make_client(temporary_directory)
            self.assertFalse(hasattr(client, "upload_access_keys"))
            self.assertFalse(hasattr(client, "download_access_keys"))


class PendingInstallClientTests(unittest.TestCase):
    def make_client(self, directory):
        config_path = Path(directory) / "firebase_config.json"
        config_path.write_text(
            json.dumps({"apiKey": "public-key", "projectId": "test-project"}),
            encoding="utf-8",
        )
        return FirebaseClient(config_path)

    def _pending_client(self, directory):
        client = self.make_client(directory)
        client.id_token = "id-token"
        client.local_id = "user-1"
        return client

    @patch("urllib.request.urlopen")
    def test_list_pending_installs_parses_documents(self, urlopen):
        with tempfile.TemporaryDirectory() as directory:
            client = self._pending_client(directory)
            urlopen.return_value = FakeResponse(
                json.dumps(
                    {
                        "documents": [
                            {
                                "name": "projects/test-project/databases/(default)/documents/users/user-1/pendingInstalls/calculator",
                                "fields": {
                                    "appId": {"stringValue": "calculator"},
                                    "status": {"stringValue": "pending"},
                                },
                            },
                            {
                                "name": "projects/test-project/databases/(default)/documents/users/user-1/pendingInstalls/pomodoro",
                                "fields": {
                                    "appId": {"stringValue": "pomodoro"},
                                    "status": {"stringValue": "failed"},
                                    "error": {"stringValue": "falha simulada"},
                                },
                            },
                        ]
                    }
                ).encode("utf-8")
            )
            requests = client.list_pending_installs("user-1")
            self.assertEqual(
                requests,
                [
                    {
                        "appId": "calculator",
                        "status": "pending",
                        "error": "",
                        "targetDeviceId": "",
                    },
                    {
                        "appId": "pomodoro",
                        "status": "failed",
                        "error": "falha simulada",
                        "targetDeviceId": "",
                    },
                ],
            )
            request = urlopen.call_args.args[0]
            self.assertIn("/users/user-1/pendingInstalls", request.full_url)
            self.assertIn("firestore.googleapis.com", request.full_url)

    @patch("urllib.request.urlopen")
    def test_list_pending_installs_empty_collection_is_empty(self, urlopen):
        with tempfile.TemporaryDirectory() as directory:
            client = self._pending_client(directory)
            urlopen.return_value = FakeResponse(b"{}")
            self.assertEqual(client.list_pending_installs("user-1"), [])

    @patch("urllib.request.urlopen")
    def test_delete_pending_install_sends_delete_and_ignores_404(self, urlopen):
        with tempfile.TemporaryDirectory() as directory:
            client = self._pending_client(directory)
            urlopen.return_value = FakeResponse(b"{}")
            client.delete_pending_install("user-1", "calculator")
            request = urlopen.call_args.args[0]
            self.assertEqual(request.method, "DELETE")
            self.assertTrue(
                request.full_url.endswith("/pendingInstalls/calculator")
            )
            urlopen.side_effect = urllib.error.HTTPError(
                "https://example.invalid/x",
                404,
                "Not Found",
                None,
                BytesIO(b'{"error":{"message":"not found"}}'),
            )
            # A request that is already gone is not an error.
            client.delete_pending_install("user-1", "calculator")

    @patch("urllib.request.urlopen")
    def test_mark_pending_install_failed_patches_status_error_and_time(self, urlopen):
        with tempfile.TemporaryDirectory() as directory:
            client = self._pending_client(directory)
            urlopen.return_value = FakeResponse(b"{}")
            client.mark_pending_install_failed(
                "user-1", "calculator", "falha simulada"
            )
            request = urlopen.call_args.args[0]
            self.assertEqual(request.method, "PATCH")
            self.assertIn("updateMask.fieldPaths=status", request.full_url)
            self.assertIn("updateMask.fieldPaths=error", request.full_url)
            payload = json.loads(request.data.decode("utf-8"))
            self.assertEqual(
                payload["fields"]["status"], {"stringValue": "failed"}
            )
            self.assertEqual(
                payload["fields"]["error"], {"stringValue": "falha simulada"}
            )
            self.assertIn("timestampValue", payload["fields"]["failedAt"])


class AccessLogClientTests(unittest.TestCase):
    def make_client(self, directory):
        config_path = Path(directory) / "firebase_config.json"
        config_path.write_text(
            json.dumps({"apiKey": "public-key", "projectId": "test-project"}),
            encoding="utf-8",
        )
        return FirebaseClient(config_path)

    def _access_client(self, directory):
        client = self.make_client(directory)
        client.id_token = "test-token"
        client.local_id = "user-1"
        return client

    @patch("urllib.request.urlopen")
    def test_log_access_posts_only_the_four_validated_fields(self, urlopen):
        with tempfile.TemporaryDirectory() as directory:
            client = self._access_client(directory)
            urlopen.return_value = FakeResponse(b"{}")
            client.log_access("user-1", "device-abcdef", "password")

            request = urlopen.call_args.args[0]
            self.assertEqual(request.method, "POST")
            self.assertIn("/users/user-1/accessLog", request.full_url)
            self.assertIn("firestore.googleapis.com", request.full_url)
            payload = json.loads(request.data.decode("utf-8"))
            self.assertEqual(
                set(payload["fields"]),
                {"createdAt", "deviceId", "method", "result"},
            )
            self.assertEqual(
                payload["fields"]["deviceId"], {"stringValue": "device-abcdef"}
            )
            self.assertEqual(
                payload["fields"]["method"], {"stringValue": "password"}
            )
            self.assertEqual(
                payload["fields"]["result"], {"stringValue": "ok"}
            )
            self.assertIn("timestampValue", payload["fields"]["createdAt"])
            # Nothing secret is ever written to the access log: no
            # password, token or code field, and no token value.
            self.assertNotIn("token", json.dumps(payload).lower())
            self.assertNotIn("code", json.dumps(payload).lower())

    @patch("urllib.request.urlopen")
    def test_list_access_log_parses_documents_newest_first(self, urlopen):
        with tempfile.TemporaryDirectory() as directory:
            client = self._access_client(directory)
            urlopen.return_value = FakeResponse(
                json.dumps(
                    {
                        "documents": [
                            {
                                "name": "projects/test-project/databases/(default)/documents/users/user-1/accessLog/entry-2",
                                "fields": {
                                    "createdAt": {
                                        "timestampValue": "2026-12-11T10:00:00Z"
                                    },
                                    "deviceId": {"stringValue": "device-2"},
                                    "method": {"stringValue": "password"},
                                    "result": {"stringValue": "ok"},
                                },
                            },
                            {
                                "name": "projects/test-project/databases/(default)/documents/users/user-1/accessLog/entry-1",
                                "fields": {
                                    "createdAt": {
                                        "timestampValue": "2026-12-10T09:00:00Z"
                                    },
                                    "deviceId": {"stringValue": "device-1"},
                                    "method": {"stringValue": "password"},
                                    "result": {"stringValue": "ok"},
                                },
                            },
                        ]
                    }
                ).encode("utf-8")
            )
            entries = client.list_access_log("user-1")
            self.assertEqual(len(entries), 2)
            self.assertEqual(entries[0]["entryId"], "entry-2")
            self.assertEqual(entries[0]["deviceId"], "device-2")
            self.assertEqual(entries[1]["entryId"], "entry-1")
            request = urlopen.call_args.args[0]
            self.assertIn("/users/user-1/accessLog", request.full_url)
            self.assertIn("orderBy=createdAt+desc", request.full_url)

    @patch("urllib.request.urlopen")
    def test_list_access_log_empty_collection_is_empty(self, urlopen):
        with tempfile.TemporaryDirectory() as directory:
            client = self._access_client(directory)
            urlopen.return_value = FakeResponse(b"{}")
            self.assertEqual(client.list_access_log("user-1"), [])


class LoginApprovalClientTests(unittest.TestCase):
    def make_client(self, directory):
        config_path = Path(directory) / "firebase_config.json"
        config_path.write_text(
            json.dumps({"apiKey": "public-key", "projectId": "test-project"}),
            encoding="utf-8",
        )
        return FirebaseClient(config_path)

    def _approval_client(self, directory):
        client = self.make_client(directory)
        client.id_token = "test-token"
        client.local_id = "user-1"
        return client

    @patch("urllib.request.urlopen")
    def test_get_setting_returns_true_false_and_none_on_404(self, urlopen):
        with tempfile.TemporaryDirectory() as directory:
            client = self._approval_client(directory)
            urlopen.return_value = FakeResponse(
                b'{"fields": {"loginApproval": {"booleanValue": true}}}'
            )
            self.assertIs(client.get_login_approval_setting("user-1"), True)
            request = urlopen.call_args.args[0]
            self.assertIn("/users/user-1/settings/security", request.full_url)
            urlopen.return_value = FakeResponse(
                b'{"fields": {"loginApproval": {"booleanValue": false}}}'
            )
            self.assertIs(client.get_login_approval_setting("user-1"), False)
            urlopen.side_effect = urllib.error.HTTPError(
                "https://example.invalid/x",
                404,
                "Not Found",
                None,
                BytesIO(b'{"error":{"message":"not found"}}'),
            )
            self.assertIsNone(client.get_login_approval_setting("user-1"))
            urlopen.side_effect = None
            urlopen.return_value = FakeResponse(
                b'{"fields": {"loginApproval": {"booleanValue": true},'
                b' "authMode": {"stringValue": "approval-only"}}}'
            )
            self.assertEqual(
                client.get_auth_mode_setting("user-1"), "approval-only"
            )

    @patch("urllib.request.urlopen")
    def test_create_approval_posts_pending_request_and_returns_id(self, urlopen):
        with tempfile.TemporaryDirectory() as directory:
            client = self._approval_client(directory)
            urlopen.return_value = FakeResponse(
                json.dumps(
                    {
                        "name": "projects/test-project/databases/(default)/documents/users/user-1/loginApprovals/abc123"
                    }
                ).encode("utf-8")
            )
            request_id = client.create_login_approval(
                "user-1", "device-1", "Test PC (Linux)"
            )
            self.assertEqual(request_id, "abc123")
            request = urlopen.call_args.args[0]
            self.assertEqual(request.method, "POST")
            self.assertIn("/users/user-1/loginApprovals", request.full_url)
            payload = json.loads(request.data.decode("utf-8"))
            self.assertEqual(
                set(payload["fields"]),
                {"deviceId", "deviceName", "source", "createdAt", "status"},
            )
            self.assertEqual(
                payload["fields"]["status"], {"stringValue": "pending"}
            )
            self.assertEqual(
                payload["fields"]["deviceName"],
                {"stringValue": "Test PC (Linux)"},
            )
            self.assertNotIn("token", json.dumps(payload).lower())
            self.assertNotIn("code", json.dumps(payload).lower())
            client.create_login_approval(
                "user-1", "device-1", "Test PC (Linux)", "unlock"
            )
            payload = json.loads(
                urlopen.call_args.args[0].data.decode("utf-8")
            )
            self.assertEqual(
                payload["fields"]["source"], {"stringValue": "unlock"}
            )

    @patch("urllib.request.urlopen")
    def test_get_and_delete_approval(self, urlopen):
        with tempfile.TemporaryDirectory() as directory:
            client = self._approval_client(directory)
            urlopen.return_value = FakeResponse(
                json.dumps(
                    {
                        "name": "projects/test-project/databases/(default)/documents/users/user-1/loginApprovals/abc123",
                        "fields": {
                            "deviceId": {"stringValue": "device-1"},
                            "deviceName": {"stringValue": "Test PC"},
                            "createdAt": {
                                "timestampValue": "2026-12-11T10:00:00Z"
                            },
                            "status": {"stringValue": "approved"},
                            "decidedAt": {
                                "timestampValue": "2026-12-11T10:00:30Z"
                            },
                        },
                    }
                ).encode("utf-8")
            )
            decision = client.get_login_approval("user-1", "abc123")
            self.assertEqual(decision["status"], "approved")
            self.assertEqual(decision["requestId"], "abc123")
            self.assertEqual(decision["deviceId"], "device-1")
            urlopen.return_value = FakeResponse(b"{}")
            client.delete_login_approval("user-1", "abc123")
            request = urlopen.call_args.args[0]
            self.assertEqual(request.method, "DELETE")
            self.assertTrue(request.full_url.endswith("/loginApprovals/abc123"))
            urlopen.side_effect = urllib.error.HTTPError(
                "https://example.invalid/x",
                404,
                "Not Found",
                None,
                BytesIO(b'{"error":{"message":"not found"}}'),
            )
            # Deleting a request that is already gone is not an error.
            client.delete_login_approval("user-1", "abc123")


class LanguageClientTests(unittest.TestCase):
    """Per-account language: users/{uid}/settings/preferences."""

    def make_client(self, directory):
        config_path = Path(directory) / "firebase_config.json"
        config_path.write_text(
            json.dumps({"apiKey": "public-key", "projectId": "test-project"}),
            encoding="utf-8",
        )
        return FirebaseClient(config_path)

    def _language_client(self, directory):
        client = self.make_client(directory)
        client.id_token = "id-token"
        client.local_id = "user-1"
        return client

    @patch("urllib.request.urlopen")
    def test_get_language_returns_pt_en_and_none_on_404(self, urlopen):
        with tempfile.TemporaryDirectory() as directory:
            client = self._language_client(directory)
            urlopen.return_value = FakeResponse(
                b'{"fields": {"language": {"stringValue": "en"}}}'
            )
            self.assertEqual(client.get_language_setting("user-1"), "en")
            request = urlopen.call_args.args[0]
            self.assertIn("/users/user-1/settings/preferences", request.full_url)
            urlopen.return_value = FakeResponse(
                b'{"fields": {"language": {"stringValue": "pt"}}}'
            )
            self.assertEqual(client.get_language_setting("user-1"), "pt")
            # An unsupported code is never returned: the caller
            # falls back to Portuguese.
            urlopen.return_value = FakeResponse(
                b'{"fields": {"language": {"stringValue": "fr"}}}'
            )
            self.assertIsNone(client.get_language_setting("user-1"))
            urlopen.side_effect = urllib.error.HTTPError(
                "https://example.invalid/x",
                404,
                "Not Found",
                None,
                BytesIO(b'{"error":{"message":"not found"}}'),
            )
            self.assertIsNone(client.get_language_setting("user-1"))

    @patch("urllib.request.urlopen")
    def test_set_language_patches_language_theme_and_updated_at(self, urlopen):
        with tempfile.TemporaryDirectory() as directory:
            client = self._language_client(directory)
            urlopen.return_value = FakeResponse(b"{}")
            client.set_language_setting("user-1", "en")

            request = urlopen.call_args.args[0]
            self.assertEqual(request.get_method(), "PATCH")
            self.assertIn("/users/user-1/settings/preferences", request.full_url)
            self.assertIn("updateMask.fieldPaths=language", request.full_url)
            self.assertIn("updateMask.fieldPaths=theme", request.full_url)
            self.assertIn("updateMask.fieldPaths=updatedAt", request.full_url)
            payload = json.loads(request.data.decode("utf-8"))
            self.assertEqual(
                set(payload["fields"]),
                {"language", "theme", "updatedAt"},
            )
            # No stored theme yet: the Batch C default rides along.
            self.assertEqual(
                payload["fields"]["theme"], {"stringValue": "auto"}
            )
            self.assertEqual(
                payload["fields"]["language"], {"stringValue": "en"}
            )
            self.assertIn("timestampValue", payload["fields"]["updatedAt"])


class PunishmentClientTests(unittest.TestCase):
    def make_client(self, directory):
        config_path = Path(directory) / "firebase_config.json"
        config_path.write_text(
            json.dumps({"apiKey": "public-key", "projectId": "test-project"}),
            encoding="utf-8",
        )
        return FirebaseClient(config_path)

    def _punish_client(self, directory):
        client = self.make_client(directory)
        client.id_token = "test-token"
        client.local_id = "user-1"
        return client

    @patch("urllib.request.urlopen")
    def test_set_punishment_patches_only_the_five_validated_fields(
        self, urlopen
    ):
        with tempfile.TemporaryDirectory() as directory:
            client = self._punish_client(directory)
            urlopen.return_value = FakeResponse(b"{}")
            client.set_punishment("user-2", "suspend", "mau comportamento", "user-1")

            request = urlopen.call_args.args[0]
            self.assertEqual(request.method, "PATCH")
            self.assertIn("/punishments/user-2", request.full_url)
            self.assertIn("firestore.googleapis.com", request.full_url)
            payload = json.loads(request.data.decode("utf-8"))
            self.assertEqual(
                set(payload["fields"]),
                {"type", "reason", "issuedBy", "issuedAt", "active"},
            )
            self.assertEqual(
                payload["fields"]["type"], {"stringValue": "suspend"}
            )
            self.assertEqual(
                payload["fields"]["reason"],
                {"stringValue": "mau comportamento"},
            )
            self.assertEqual(
                payload["fields"]["issuedBy"], {"stringValue": "user-1"}
            )
            self.assertEqual(
                payload["fields"]["active"], {"booleanValue": True}
            )
            self.assertIn("timestampValue", payload["fields"]["issuedAt"])
            self.assertNotIn("expiresAt", payload["fields"])
            # No secret is ever written to a punishment: no password,
            # token or code field, and no token value.
            self.assertNotIn("token", json.dumps(payload).lower())
            self.assertNotIn("code", json.dumps(payload).lower())

    @patch("urllib.request.urlopen")
    def test_get_punishment_parses_the_record_and_404_is_none(self, urlopen):
        with tempfile.TemporaryDirectory() as directory:
            client = self._punish_client(directory)
            urlopen.return_value = FakeResponse(
                json.dumps(
                    {
                        "name": "projects/test-project/databases/(default)/documents/punishments/user-2",
                        "fields": {
                            "type": {"stringValue": "ban"},
                            "reason": {"stringValue": "conta banida"},
                            "issuedBy": {"stringValue": "user-1"},
                            "issuedAt": {
                                "timestampValue": "2026-12-11T10:00:00Z"
                            },
                            "active": {"booleanValue": True},
                        },
                    }
                ).encode("utf-8")
            )
            record = client.get_punishment("user-2")
            self.assertEqual(record["uid"], "user-2")
            self.assertEqual(record["type"], "ban")
            self.assertEqual(record["reason"], "conta banida")
            self.assertTrue(record["active"])
            urlopen.side_effect = urllib.error.HTTPError(
                "https://example.invalid/x",
                404,
                "Not Found",
                None,
                BytesIO(b'{"error":{"message":"not found"}}'),
            )
            self.assertIsNone(client.get_punishment("user-2"))

    @patch("urllib.request.urlopen")
    def test_delete_punishment_returns_false_on_404(self, urlopen):
        with tempfile.TemporaryDirectory() as directory:
            client = self._punish_client(directory)
            urlopen.return_value = FakeResponse(b"{}")
            self.assertTrue(client.delete_punishment("user-2"))
            request = urlopen.call_args.args[0]
            self.assertEqual(request.method, "DELETE")
            self.assertTrue(request.full_url.endswith("/punishments/user-2"))
            urlopen.side_effect = urllib.error.HTTPError(
                "https://example.invalid/x",
                404,
                "Not Found",
                None,
                BytesIO(b'{"error":{"message":"not found"}}'),
            )
            self.assertFalse(client.delete_punishment("user-2"))

    @patch("urllib.request.urlopen")
    def test_list_punishments_parses_documents_newest_first(self, urlopen):
        with tempfile.TemporaryDirectory() as directory:
            client = self._punish_client(directory)
            urlopen.return_value = FakeResponse(
                json.dumps(
                    {
                        "documents": [
                            {
                                "name": "projects/test-project/databases/(default)/documents/punishments/user-3",
                                "fields": {
                                    "type": {"stringValue": "suspend"},
                                    "reason": {"stringValue": "conta suspensa"},
                                    "issuedBy": {"stringValue": "user-1"},
                                    "issuedAt": {
                                        "timestampValue": "2026-12-10T09:00:00Z"
                                    },
                                    "active": {"booleanValue": True},
                                },
                            },
                            {
                                "name": "projects/test-project/databases/(default)/documents/punishments/user-2",
                                "fields": {
                                    "type": {"stringValue": "warn"},
                                    "reason": {"stringValue": "primeiro aviso"},
                                    "issuedBy": {"stringValue": "user-1"},
                                    "issuedAt": {
                                        "timestampValue": "2026-12-11T10:00:00Z"
                                    },
                                    "active": {"booleanValue": True},
                                },
                            },
                        ]
                    }
                ).encode("utf-8")
            )
            # The server returns them oldest first; the client sorts
            # newest first locally, so no extra index is needed.
            records = client.list_punishments()
            self.assertEqual(len(records), 2)
            self.assertEqual(records[0]["uid"], "user-2")
            self.assertEqual(records[0]["type"], "warn")
            self.assertEqual(records[1]["uid"], "user-3")
            request = urlopen.call_args.args[0]
            self.assertIn("/punishments", request.full_url)
            self.assertNotIn("orderBy", request.full_url)

    def _rtdb_client(self, directory):
        config_path = Path(directory) / "firebase_config.json"
        config_path.write_text(
            json.dumps(
                {
                    "apiKey": "public-key",
                    "projectId": "test-project",
                    "databaseURL": "https://test-project-default-rtdb.europe-west1.firebasedatabase.app/",
                }
            ),
            encoding="utf-8",
        )
        client = FirebaseClient(config_path)
        client.id_token = "id-token"
        client.local_id = "user-1"
        return client

    @patch("urllib.request.urlopen")
    def test_list_hack_warnings_reads_rtdb_newest_first(self, urlopen):
        with tempfile.TemporaryDirectory() as directory:
            client = self._rtdb_client(directory)
            urlopen.return_value = FakeResponse(
                json.dumps(
                    {
                        "-push-old": {
                            "uid": "user-3",
                            "targetUid": "",
                            "message": "A minha conta foi atacada.",
                            "email": "user@example.com",
                            "createdAt": "2026-12-10T10:00:00+00:00",
                        },
                        "-push-new": {
                            "uid": "user-4",
                            "targetUid": "user-9",
                            "message": "Outra conta a fazer trapalhices.",
                            "email": "other@example.com",
                            "createdAt": "2026-12-11T10:00:00+00:00",
                        },
                        "-push-bad": {"uid": "user-4", "message": "curto"},
                    }
                ).encode("utf-8")
            )
            warnings = client.list_hack_warnings()
            self.assertEqual(len(warnings), 2)
            self.assertEqual(warnings[0]["reporterUid"], "user-4")
            self.assertEqual(warnings[0]["warningId"], "-push-new")
            self.assertEqual(warnings[1]["reporterUid"], "user-3")
            self.assertEqual(warnings[1]["warningId"], "-push-old")
            request = urlopen.call_args.args[0]
            self.assertIn("/hackWarnings.json", request.full_url)
            self.assertIn("orderBy=%22createdAt%22", request.full_url)
            self.assertIn("limitToLast=20", request.full_url)
            self.assertNotIn(":runQuery", request.full_url)

    @patch("urllib.request.urlopen")
    def test_list_reports_reads_rtdb_newest_first(self, urlopen):
        with tempfile.TemporaryDirectory() as directory:
            client = self._rtdb_client(directory)
            urlopen.return_value = FakeResponse(
                json.dumps(
                    {
                        "-push-old": {
                            "uid": "user-3",
                            "pageId": "terminal-admin",
                            "message": "Esta página tem um erro.",
                            "email": "user@example.com",
                            "createdAt": "2026-12-10T10:00:00+00:00",
                        },
                        "-push-new": {
                            "uid": "user-4",
                            "pageId": "avisos-punicoes",
                            "message": "Outra página com um erro.",
                            "email": "other@example.com",
                            "createdAt": "2026-12-11T10:00:00+00:00",
                        },
                        "-push-bad": {"uid": "user-4", "message": "curto"},
                    }
                ).encode("utf-8")
            )
            reports = client.list_reports()
            self.assertEqual(len(reports), 2)
            self.assertEqual(reports[0]["uid"], "user-4")
            self.assertEqual(reports[0]["reportId"], "-push-new")
            self.assertEqual(reports[1]["uid"], "user-3")
            self.assertEqual(reports[1]["reportId"], "-push-old")
            request = urlopen.call_args.args[0]
            self.assertIn("/reports.json", request.full_url)
            self.assertIn("orderBy=%22createdAt%22", request.full_url)
            self.assertIn("limitToLast=20", request.full_url)
            self.assertNotIn(":runQuery", request.full_url)

    def test_list_reports_without_database_url_reports_not_configured(self):
        with tempfile.TemporaryDirectory() as directory:
            client = self._punish_client(directory)
            with self.assertRaises(RTDBError) as error:
                client.list_reports()
            self.assertIn("não está configurada", str(error.exception))

    @patch("urllib.request.urlopen")
    def test_list_devices_and_revoke_device(self, urlopen):
        with tempfile.TemporaryDirectory() as directory:
            client = self._punish_client(directory)
            urlopen.return_value = FakeResponse(
                json.dumps(
                    {
                        "documents": [
                            {
                                "name": "projects/test-project/databases/(default)/documents/users/user-2/devices/device-a",
                                "fields": {
                                    "name": {"stringValue": "PC"},
                                    "revoked": {"booleanValue": False},
                                    "activated": {"booleanValue": True},
                                },
                            }
                        ]
                    }
                ).encode("utf-8")
            )
            devices = client.list_devices("user-2")
            self.assertEqual(len(devices), 1)
            self.assertEqual(devices[0]["deviceId"], "device-a")
            self.assertEqual(devices[0]["name"], "PC")
            self.assertFalse(devices[0]["revoked"])
            urlopen.return_value = FakeResponse(b"{}")
            client.revoke_device("user-2", "device-a")
            request = urlopen.call_args.args[0]
            self.assertEqual(request.method, "PATCH")
            self.assertIn("/users/user-2/devices/device-a", request.full_url)
            self.assertIn("updateMask.fieldPaths=revoked", request.full_url)
            payload = json.loads(request.data.decode("utf-8"))
            self.assertEqual(
                payload["fields"]["revoked"], {"booleanValue": True}
            )


if __name__ == "__main__":
    unittest.main()