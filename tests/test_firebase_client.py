import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from caoatrevido_os.firebase_client import FirebaseClient


class FakeResponse:
    def __init__(self, body):
        self.body = body

    def __enter__(self):
        return self

    def __exit__(self, _exc_type, _exc_value, _traceback):
        del _exc_type, _exc_value, _traceback
        return False

    def read(self):
        return self.body


class FirebaseClientTests(unittest.TestCase):
    def make_client(self, directory):
        config_path = Path(directory) / "firebase_config.json"
        config_path.write_text(
            json.dumps({"apiKey": "public-key", "projectId": "test-project"}),
            encoding="utf-8",
        )
        return FirebaseClient(config_path)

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


if __name__ == "__main__":
    unittest.main()