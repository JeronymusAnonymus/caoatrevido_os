import json
import unittest
import urllib.error
from unittest.mock import patch

from caoatrevido_os.realtime import (
    RTDBError,
    RealtimeDatabase,
    conversation_id,
)


class FakeHTTPResponse:
    def __init__(self, body: bytes) -> None:
        self._body = body

    def read(self) -> bytes:
        return self._body

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


class RealtimeDatabaseTests(unittest.TestCase):
    def setUp(self) -> None:
        self.seen_urls = []
        self.body = b"null"
        self.database = RealtimeDatabase(
            "https://example-default-rtdb.europe-west1.firebasedatabase.app",
            lambda: "id-token-1",
        )

    def _fake_urlopen(self, request, timeout=None):
        self.seen_urls.append(request.full_url)
        return FakeHTTPResponse(self.body)

    def test_get_reads_a_json_path_with_the_auth_token(self):
        self.body = b'{"board": "X        "}'
        with patch(
            "caoatrevido_os.realtime.urllib.request.urlopen",
            side_effect=self._fake_urlopen,
        ):
            result = self.database.get("games/tictactoe/abc123")
        self.assertEqual(result, {"board": "X        "})
        url = self.seen_urls[0]
        self.assertIn("games/tictactoe/abc123.json?auth=id-token-1", url)
        self.assertTrue(url.startswith("https://example-default-rtdb"))

    def test_get_with_query_reads_the_last_messages_in_order(self):
        self.body = b'{"-N1": {"from": "a", "text": "ol\\u00e1"}}'
        with patch(
            "caoatrevido_os.realtime.urllib.request.urlopen",
            side_effect=self._fake_urlopen,
        ):
            result = self.database.get(
                "chat/general/messages",
                query={"orderBy": '"$key"', "limitToLast": "20"},
            )
        self.assertEqual(result, {"-N1": {"from": "a", "text": "olá"}})
        url = self.seen_urls[0]
        self.assertIn("chat/general/messages.json?auth=id-token-1", url)
        # orderBy="$key" is URL-encoded (the quotes and the $).
        self.assertIn("orderBy=%22%24key%22", url)
        self.assertIn("limitToLast=20", url)

    def test_missing_path_returns_none(self):
        self.body = b"null"
        with patch(
            "caoatrevido_os.realtime.urllib.request.urlopen",
            side_effect=self._fake_urlopen,
        ):
            self.assertIsNone(self.database.get("chat/general/messages"))

    def test_post_returns_the_server_push_key(self):
        self.body = b'{"name": "-Nxyz123"}'
        with patch(
            "caoatrevido_os.realtime.urllib.request.urlopen",
            side_effect=self._fake_urlopen,
        ):
            key = self.database.post(
                "chat/dm/a_b/messages", {"from": "a", "text": "olá"}
            )
        self.assertEqual(key, "-Nxyz123")

    def test_put_and_patch_send_json_bodies(self):
        self.body = b'{"ok": true}'
        sent = {}

        def fake_urlopen(request, timeout=None):
            sent["method"] = request.get_method()
            sent["data"] = json.loads(request.data.decode("utf-8"))
            return FakeHTTPResponse(self.body)

        with patch(
            "caoatrevido_os.realtime.urllib.request.urlopen",
            side_effect=fake_urlopen,
        ):
            self.database.put("games/tictactoe/c1", {"board": "         "})
            self.assertEqual(sent["method"], "PUT")
            self.database.patch("games/tictactoe/c1", {"turn": "O"})
            self.assertEqual(sent["method"], "PATCH")
            self.assertEqual(sent["data"], {"turn": "O"})

    def test_missing_database_url_is_unavailable_not_a_crash(self):
        database = RealtimeDatabase(None, lambda: "id-token-1")
        self.assertFalse(database.configured)
        with self.assertRaises(RTDBError) as caught:
            database.get("games/tictactoe/abc")
        self.assertIn("não está configurada", str(caught.exception))

    def test_no_session_token_is_an_error(self):
        database = RealtimeDatabase("https://example.com", lambda: None)
        self.assertTrue(database.configured)
        with self.assertRaises(RTDBError) as caught:
            database.get("games/tictactoe/abc")
        self.assertIn("sessão iniciada", str(caught.exception))

    def test_http_404_means_the_database_is_not_enabled(self):
        def failing_urlopen(request, timeout=None):
            raise urllib.error.HTTPError(
                request.full_url, 404, "Not Found", {}, None
            )

        with patch(
            "caoatrevido_os.realtime.urllib.request.urlopen",
            side_effect=failing_urlopen,
        ):
            with self.assertRaises(RTDBError) as caught:
                self.database.get("games/tictactoe/abc")
        self.assertIn("não existe", str(caught.exception))

    def test_http_403_is_a_rules_error(self):
        def failing_urlopen(request, timeout=None):
            raise urllib.error.HTTPError(
                request.full_url, 403, "Forbidden", {}, None
            )

        with patch(
            "caoatrevido_os.realtime.urllib.request.urlopen",
            side_effect=failing_urlopen,
        ):
            with self.assertRaises(RTDBError) as caught:
                self.database.get("games/tictactoe/abc")
        self.assertIn("regras", str(caught.exception))

    def test_delete_of_a_missing_path_is_not_an_error(self):
        def failing_urlopen(request, timeout=None):
            raise urllib.error.HTTPError(
                request.full_url, 404, "Not Found", {}, None
            )

        with patch(
            "caoatrevido_os.realtime.urllib.request.urlopen",
            side_effect=failing_urlopen,
        ):
            self.database.delete("games/tictactoe/abc")

    def test_conversation_id_is_the_same_for_both_sides(self):
        self.assertEqual(conversation_id("uid-b", "uid-a"), "uid-a_uid-b")
        self.assertEqual(conversation_id("uid-a", "uid-b"), "uid-a_uid-b")
        self.assertEqual(conversation_id("same", "same"), "same_same")


if __name__ == "__main__":
    unittest.main()
