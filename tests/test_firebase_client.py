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
    def test_access_key_hashes_use_shared_system_document(self, urlopen):
        urlopen.return_value = FakeResponse(b"{}")
        hashes = {
            "version": 1,
            "iterations": 180000,
            "keys": [{"salt": "aabb", "digest": "ccdd"}],
        }
        with tempfile.TemporaryDirectory() as temporary_directory:
            client = self.make_client(temporary_directory)
            client.id_token = "test-token"
            client.local_id = "uid-private"
            client.upload_access_key_hashes(hashes)

            request = urlopen.call_args.args[0]
            document = json.loads(request.data.decode("utf-8"))
            stored = json.loads(document["fields"]["payload"]["stringValue"])
            self.assertIn("/documents/systemConfig/accessKeys", request.full_url)
            self.assertNotIn("uid-private", request.full_url)
            self.assertEqual(stored, hashes)
            self.assertEqual(request.get_header("Authorization"), "Bearer test-token")

    @patch("urllib.request.urlopen")
    def test_download_access_key_hashes_reads_the_firestore_payload(self, urlopen):
        hashes = {"version": 1, "iterations": 180000, "keys": []}
        body = json.dumps(
            {"fields": {"payload": {"stringValue": json.dumps(hashes)}}}
        ).encode("utf-8")
        urlopen.return_value = FakeResponse(body)
        with tempfile.TemporaryDirectory() as temporary_directory:
            client = self.make_client(temporary_directory)
            client.id_token = "test-token"
            client.local_id = "uid-private"

            self.assertEqual(client.download_access_key_hashes(), hashes)

    @patch("urllib.request.urlopen")
    def test_firestore_permission_error_has_wiki_id(self, urlopen):
        urlopen.side_effect = urllib.error.HTTPError(
            "https://firestore.googleapis.com/v1/projects/test-project/"
            "databases/(default)/documents/systemConfig/accessKeys",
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
                client.download_access_key_hashes()

            self.assertIn("CAO26x00002", str(error.exception))

    @patch("urllib.request.urlopen")
    def test_invalid_token_payload_json_has_wiki_id(self, urlopen):
        urlopen.return_value = FakeResponse(
            b'{"fields":{"payload":{"stringValue":"not-json"}}}'
        )
        with tempfile.TemporaryDirectory() as temporary_directory:
            client = self.make_client(temporary_directory)
            client.id_token = "test-token"
            client.local_id = "user-1"

            with self.assertRaises(FirebaseError) as error:
                client.download_access_key_hashes()

            self.assertIn("CAO26x00003", str(error.exception))


if __name__ == "__main__":
    unittest.main()