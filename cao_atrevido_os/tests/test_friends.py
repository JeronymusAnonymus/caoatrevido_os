"""Friends: one shared friendship document in Firestore.

A friendship is a single document in the top-level "friendships"
collection, id userA + "_" + userB (userA is the requester, userB
the target). status is "pending" until the target accepts it,
then "accepted". Only the two users in the record may read or
write it — not even the admin.
"""

from io import BytesIO
import json
import tempfile
import unittest
import urllib.error
from pathlib import Path
from unittest.mock import patch

from caoatrevido_os.admin import (
    MAX_FRIENDS,
    format_friendship,
    format_friendships,
    friendship_accept_fields,
    friendship_fields,
    friendship_other_email,
    friendship_other_side,
    parse_friendship_document,
)
from caoatrevido_os.commands import CommandEngine
from caoatrevido_os.firebase_client import FirebaseClient, FirebaseError
from caoatrevido_os.languages import translate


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


def http_404():
    return urllib.error.HTTPError(
        "https://example.invalid/x",
        404,
        "Not Found",
        None,
        BytesIO(b'{"error":{"message":"not found"}}'),
    )


def http_403():
    return urllib.error.HTTPError(
        "https://example.invalid/x",
        403,
        "Forbidden",
        None,
        BytesIO(b'{"error":{"message":"permission denied"}}'),
    )


def friendship_document(friendship_id, **overrides):
    fields = {
        "userA": {"stringValue": "user-1"},
        "userB": {"stringValue": "user-2"},
        "emailA": {"stringValue": "one@example.com"},
        "emailB": {"stringValue": ""},
        "status": {"stringValue": "pending"},
        "createdAt": {"timestampValue": "2026-12-11T10:00:00Z"},
    }
    fields.update(overrides)
    return {
        "name": "projects/test-project/databases/(default)/documents/friendships/"
        + friendship_id,
        "fields": fields,
    }


class FriendshipFieldsTests(unittest.TestCase):
    def test_fields_are_only_the_six_validated_ones(self):
        fields = friendship_fields("user-1", "user-2", "one@example.com")
        self.assertEqual(
            set(fields),
            {"userA", "userB", "emailA", "emailB", "status", "createdAt"},
        )
        self.assertEqual(fields["userA"], {"stringValue": "user-1"})
        self.assertEqual(fields["userB"], {"stringValue": "user-2"})
        self.assertEqual(fields["emailA"], {"stringValue": "one@example.com"})
        self.assertEqual(fields["emailB"], {"stringValue": ""})
        self.assertEqual(fields["status"], {"stringValue": "pending"})
        self.assertIn("timestampValue", fields["createdAt"])
        # No secret is ever written to a friendship.
        self.assertNotIn("token", json.dumps(fields).lower())

    def test_fields_reject_self_requests_and_bad_uids(self):
        with self.assertRaises(ValueError):
            friendship_fields("user-1", "user-1", "one@example.com")
        with self.assertRaises(ValueError):
            friendship_fields("user-1", "bad uid!", "one@example.com")
        with self.assertRaises(ValueError):
            friendship_fields("", "user-2", "one@example.com")
        with self.assertRaises(ValueError):
            friendship_fields("user-1", "user-2", "x" * 255)

    def test_accept_fields_are_only_status_email_and_decided_at(self):
        fields = friendship_accept_fields("two@example.com")
        self.assertEqual(
            set(fields), {"status", "emailB", "decidedAt"}
        )
        self.assertEqual(fields["status"], {"stringValue": "accepted"})
        self.assertEqual(fields["emailB"], {"stringValue": "two@example.com"})
        self.assertIn("timestampValue", fields["decidedAt"])

    def test_parse_full_and_pending_documents(self):
        parsed = parse_friendship_document(
            friendship_document(
                "user-1_user-2",
                emailB={"stringValue": "two@example.com"},
                status={"stringValue": "accepted"},
                decidedAt={"timestampValue": "2026-12-11T11:00:00Z"},
            )
        )
        self.assertEqual(parsed["friendshipId"], "user-1_user-2")
        self.assertEqual(parsed["userA"], "user-1")
        self.assertEqual(parsed["userB"], "user-2")
        self.assertEqual(parsed["emailA"], "one@example.com")
        self.assertEqual(parsed["emailB"], "two@example.com")
        self.assertEqual(parsed["status"], "accepted")
        self.assertEqual(parsed["createdAt"], "2026-12-11T10:00:00Z")
        self.assertEqual(parsed["decidedAt"], "2026-12-11T11:00:00Z")
        pending = parse_friendship_document(
            friendship_document("user-1_user-2")
        )
        self.assertEqual(pending["status"], "pending")
        self.assertIsNone(pending["decidedAt"])
        self.assertEqual(pending["emailB"], "")

    def test_parse_rejects_wrong_shapes(self):
        self.assertIsNone(parse_friendship_document(None))
        self.assertIsNone(parse_friendship_document({}))
        bad = friendship_document(
            "user-1_user-2",
            status={"stringValue": "blocked"},
        )
        self.assertIsNone(parse_friendship_document(bad))
        bad = friendship_document(
            "user-1_user-2",
            userA={"stringValue": "user-1"},
            userB={"stringValue": "user-1"},
        )
        self.assertIsNone(parse_friendship_document(bad))
        bad = friendship_document(
            "user-1_user-2",
            createdAt={"stringValue": "not a timestamp"},
        )
        self.assertIsNone(parse_friendship_document(bad))
        self.assertIsNone(
            parse_friendship_document(
                friendship_document("user-1_user-2", extra={"stringValue": "x"})
            )
        )

    def test_other_side_and_email(self):
        parsed = parse_friendship_document(
            friendship_document(
                "user-1_user-2",
                emailB={"stringValue": "two@example.com"},
            )
        )
        self.assertEqual(friendship_other_side(parsed, "user-1"), "user-2")
        self.assertEqual(friendship_other_side(parsed, "user-2"), "user-1")
        self.assertEqual(friendship_other_side(parsed, "user-3"), "")
        self.assertEqual(
            friendship_other_email(parsed, "user-1"), "two@example.com"
        )
        self.assertEqual(
            friendship_other_email(parsed, "user-2"), "one@example.com"
        )
        self.assertEqual(friendship_other_email(parsed, "user-3"), "")

    def test_format_shows_the_other_side_and_status(self):
        parsed = parse_friendship_document(
            friendship_document(
                "user-1_user-2",
                emailB={"stringValue": "two@example.com"},
            )
        )
        line = format_friendship(parsed, "user-1")
        self.assertIn("two@example.com", line)
        self.assertIn("user-2", line)
        self.assertIn("pedido pendente", line)
        self.assertEqual(format_friendships([], "user-1"), "")
        accepted = parse_friendship_document(
            friendship_document(
                "user-1_user-2",
                emailB={"stringValue": "two@example.com"},
                status={"stringValue": "accepted"},
                decidedAt={"timestampValue": "2026-12-11T11:00:00Z"},
            )
        )
        self.assertIn("two@example.com", format_friendships([accepted], "user-1"))
        self.assertEqual(MAX_FRIENDS, 20)

    def test_format_shows_the_profile_name_badge_and_color(self):
        parsed = parse_friendship_document(
            friendship_document(
                "user-1_user-2",
                emailB={"stringValue": "two@example.com"},
                status={"stringValue": "accepted"},
                decidedAt={"timestampValue": "2026-12-11T11:00:00Z"},
            )
        )
        premium = {
            "displayName": "Cao",
            "bio": "",
            "accentColor": "roxo",
            "tier": "premium",
        }
        # The profile display name replaces the UID, with the badge;
        # the email stays, so the line is still identifiable.
        line = format_friendship(parsed, "user-1", premium)
        self.assertIn("Cao ★ Premium", line)
        self.assertIn("two@example.com", line)
        self.assertNotIn("user-2", line)
        colored = format_friendship(parsed, "user-1", premium, True)
        self.assertIn("\033[38;5;", colored)
        self.assertIn("Cao ★ Premium", colored)
        # Starter gets the name but no badge and no color.
        starter = {**premium, "tier": "starter"}
        line = format_friendship(parsed, "user-1", starter, True)
        self.assertIn("Cao", line)
        self.assertNotIn("★", line)
        self.assertNotIn("\033[", line)
        # Without a profile the line is exactly as before.
        line = format_friendship(parsed, "user-1")
        self.assertIn("user-2", line)
        self.assertIn("two@example.com", line)
        # format_friendships resolves each friend's profile by UID.
        self.assertIn(
            "Cao ★ Premium",
            format_friendships(
                [parsed], "user-1", {"user-2": premium}
            ),
        )
        # The @nick shows next to the name when the profile has one.
        with_nick = {**premium, "nick": "cao_atrevido"}
        line = format_friendship(parsed, "user-1", with_nick)
        self.assertIn("Cao (@cao_atrevido) ★ Premium", line)


class FriendClientTests(unittest.TestCase):
    def make_client(self, directory):
        config_path = Path(directory) / "firebase_config.json"
        config_path.write_text(
            json.dumps({"apiKey": "public-key", "projectId": "test-project"}),
            encoding="utf-8",
        )
        return FirebaseClient(config_path)

    def _friend_client(self, directory):
        client = self.make_client(directory)
        client.id_token = "test-token"
        client.local_id = "user-1"
        client.email = "one@example.com"
        return client

    @patch("urllib.request.urlopen")
    def test_send_friend_request_patches_the_pending_document(
        self, urlopen
    ):
        with tempfile.TemporaryDirectory() as directory:
            client = self._friend_client(directory)
            urlopen.return_value = FakeResponse(b"{}")
            friendship_id = client.send_friend_request("user-2")
            self.assertEqual(friendship_id, "user-1_user-2")
            request = urlopen.call_args.args[0]
            self.assertEqual(request.method, "PATCH")
            self.assertTrue(
                request.full_url.endswith("/friendships/user-1_user-2")
            )
            self.assertIn("firestore.googleapis.com", request.full_url)
            payload = json.loads(request.data.decode("utf-8"))
            self.assertEqual(
                set(payload["fields"]),
                {"userA", "userB", "emailA", "emailB", "status", "createdAt"},
            )
            self.assertEqual(
                payload["fields"]["status"], {"stringValue": "pending"}
            )
            self.assertEqual(
                payload["fields"]["emailB"], {"stringValue": ""}
            )

    @patch("urllib.request.urlopen")
    def test_send_friend_request_needs_sign_in(self, urlopen):
        with tempfile.TemporaryDirectory() as directory:
            client = self.make_client(directory)
            with self.assertRaises(FirebaseError):
                client.send_friend_request("user-2")
            urlopen.assert_not_called()

    @patch("urllib.request.urlopen")
    def test_friendship_exists_checks_both_directions(self, urlopen):
        with tempfile.TemporaryDirectory() as directory:
            client = self._friend_client(directory)
            # No record in either direction: both GETs 404.
            urlopen.side_effect = [http_404(), http_404()]
            self.assertFalse(client.friendship_exists("user-2"))
            self.assertEqual(urlopen.call_count, 2)
            first_url = urlopen.call_args_list[0].args[0].full_url
            self.assertTrue(first_url.endswith("/friendships/user-1_user-2"))
            second_url = urlopen.call_args_list[1].args[0].full_url
            self.assertTrue(second_url.endswith("/friendships/user-2_user-1"))
            # A record in the other direction is enough.
            urlopen.reset_mock()
            urlopen.side_effect = [
                http_404(),
                FakeResponse(b'{"name": "x"}'),
            ]
            self.assertTrue(client.friendship_exists("user-2"))
            # A record in my direction stops after the first GET.
            urlopen.reset_mock()
            urlopen.return_value = FakeResponse(b'{"name": "x"}')
            urlopen.side_effect = None
            self.assertTrue(client.friendship_exists("user-2"))
            self.assertEqual(urlopen.call_count, 1)
            # The rules published before 14 Dec 2026 denied the
            # existence get itself (403, resource.data on a missing
            # document) — that denial broke adding friends, so it
            # reads as "no record found", never as a failure.
            urlopen.reset_mock()
            urlopen.side_effect = [http_403(), http_403()]
            self.assertFalse(client.friendship_exists("user-2"))

    @patch("urllib.request.urlopen")
    def test_list_friendships_merges_both_queries_newest_first(
        self, urlopen
    ):
        with tempfile.TemporaryDirectory() as directory:
            client = self._friend_client(directory)
            mine = friendship_document(
                "user-1_user-2",
                emailB={"stringValue": "two@example.com"},
                status={"stringValue": "accepted"},
                decidedAt={"timestampValue": "2026-12-11T11:00:00Z"},
            )
            theirs = friendship_document(
                "user-3_user-1",
                userA={"stringValue": "user-3"},
                userB={"stringValue": "user-1"},
                emailA={"stringValue": "three@example.com"},
                createdAt={"timestampValue": "2026-12-11T09:00:00Z"},
            )
            urlopen.side_effect = [
                FakeResponse(
                    json.dumps(
                        [{"document": mine}, {"document": theirs}]
                    ).encode("utf-8")
                ),
                FakeResponse(
                    json.dumps([{"document": theirs}]).encode("utf-8")
                ),
            ]
            friendships = client.list_friendships()
            # The shared record appears once, newest first.
            self.assertEqual(
                [item["friendshipId"] for item in friendships],
                ["user-1_user-2", "user-3_user-1"],
            )
            self.assertEqual(friendships[0]["status"], "accepted")
            self.assertEqual(friendships[1]["status"], "pending")
            # Both queries ran: userA == me, then userB == me.
            self.assertEqual(urlopen.call_count, 2)
            first = json.loads(urlopen.call_args_list[0].args[0].data)
            second = json.loads(urlopen.call_args_list[1].args[0].data)
            self.assertEqual(
                first["structuredQuery"]["where"]["fieldFilter"]["field"][
                    "fieldPath"
                ],
                "userA",
            )
            self.assertEqual(
                second["structuredQuery"]["where"]["fieldFilter"]["field"][
                    "fieldPath"
                ],
                "userB",
            )

    @patch("urllib.request.urlopen")
    def test_accept_friend_request_patches_only_the_three_fields(
        self, urlopen
    ):
        with tempfile.TemporaryDirectory() as directory:
            client = self._friend_client(directory)
            urlopen.return_value = FakeResponse(b"{}")
            client.accept_friend_request("user-2_user-1")
            request = urlopen.call_args.args[0]
            self.assertEqual(request.method, "PATCH")
            self.assertTrue(
                request.full_url.startswith(
                    "https://firestore.googleapis.com/v1/projects/"
                    "test-project/databases/(default)/documents/"
                    "friendships/user-2_user-1?"
                )
            )
            self.assertIn("updateMask.fieldPaths=status", request.full_url)
            self.assertIn("updateMask.fieldPaths=emailB", request.full_url)
            self.assertIn("updateMask.fieldPaths=decidedAt", request.full_url)
            payload = json.loads(request.data.decode("utf-8"))
            self.assertEqual(
                set(payload["fields"]), {"status", "emailB", "decidedAt"}
            )
            self.assertEqual(
                payload["fields"]["status"], {"stringValue": "accepted"}
            )
            self.assertEqual(
                payload["fields"]["emailB"],
                {"stringValue": "one@example.com"},
            )

    @patch("urllib.request.urlopen")
    def test_delete_friendship_returns_false_on_404(self, urlopen):
        with tempfile.TemporaryDirectory() as directory:
            client = self._friend_client(directory)
            urlopen.return_value = FakeResponse(b"{}")
            self.assertTrue(client.delete_friendship("user-1_user-2"))
            request = urlopen.call_args.args[0]
            self.assertEqual(request.method, "DELETE")
            self.assertTrue(
                request.full_url.endswith("/friendships/user-1_user-2")
            )
            urlopen.side_effect = http_404()
            self.assertFalse(client.delete_friendship("user-1_user-2"))


class FriendsCommandTests(unittest.TestCase):
    def setUp(self):
        self.engine = CommandEngine(
            is_admin=lambda: False,
            language_fn=lambda key, **values: translate(key, "pt", **values),
        )

    def test_friends_lists_by_default(self):
        result = self.engine.execute("friends")
        self.assertEqual(result.action, "friends:list")

    def test_friends_requests_lists_incoming(self):
        result = self.engine.execute("friends requests")
        self.assertEqual(result.action, "friends:requests")

    def test_friends_add_accept_decline_remove(self):
        for subcommand in ("add", "accept", "decline", "remove"):
            result = self.engine.execute(f"friends {subcommand} user-2")
            self.assertEqual(
                result.action, f"friends:{subcommand}:user-2", subcommand
            )
            # People are found by @nick; cli.py resolves it.
            result = self.engine.execute(f"friends {subcommand} @maria")
            self.assertEqual(
                result.action, f"friends:{subcommand}:@maria", subcommand
            )

    def test_friends_rejects_invalid_uids_and_bad_usage(self):
        result = self.engine.execute("friends add bad-uid!")
        self.assertIsNone(result.action)
        self.assertIn("@nick", result.output)
        result = self.engine.execute("friends add @ab")
        self.assertIsNone(result.action)
        self.assertIn("@nick", result.output)
        result = self.engine.execute("friends add bad uid")
        self.assertIsNone(result.action)
        self.assertIn("Uso:", result.output)
        result = self.engine.execute("friends add")
        self.assertIsNone(result.action)
        self.assertIn("Uso:", result.output)
        result = self.engine.execute("friends something")
        self.assertIsNone(result.action)
        self.assertIn("Uso:", result.output)
        result = self.engine.execute("friends requests extra")
        self.assertIsNone(result.action)
        self.assertIn("Uso:", result.output)

    def test_friends_is_not_a_safe_command(self):
        self.assertNotIn("friends", self.engine.SAFE_COMMANDS)

    def test_friends_help_is_listed(self):
        result = self.engine.execute("help")
        self.assertIn("friends", result.output)


if __name__ == "__main__":
    unittest.main()
