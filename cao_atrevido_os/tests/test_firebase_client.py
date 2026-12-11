from io import BytesIO
import json
import tempfile
import unittest
import urllib.error
from pathlib import Path
from unittest.mock import patch

from caoatrevido_os.firebase_client import FirebaseClient, FirebaseError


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
                    {"appId": "calculator", "status": "pending", "error": ""},
                    {
                        "appId": "pomodoro",
                        "status": "failed",
                        "error": "falha simulada",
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


if __name__ == "__main__":
    unittest.main()