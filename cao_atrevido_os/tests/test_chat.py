"""Terminal chat over the Realtime Database.

Direct messages between friends (chat/dm/{conv}/messages) and
one general channel (chat/general/messages). A message is
exactly what the draft RTDB rules validate: {"from", "text",
"createdAt"} — text 1-500 characters, no email ever written to
the shared database.
"""

import unittest

from caoatrevido_os.chat import (
    GENERAL_CHANNEL,
    GENERAL_PATH,
    MAX_MESSAGE_LENGTH,
    MAX_MESSAGES_SHOWN,
    clean_message,
    dm_path,
    format_message,
    format_messages,
    general_path,
    message_fields,
    parse_message,
    parse_messages,
    read_query,
)


class ChatPathsTests(unittest.TestCase):
    def test_dm_path_is_the_same_from_both_sides(self):
        self.assertEqual(
            dm_path("user-1", "user-2"), dm_path("user-2", "user-1")
        )
        self.assertEqual(
            dm_path("user-1", "user-2"),
            "chat/dm/user-1_user-2/messages",
        )

    def test_general_channel_path_and_name(self):
        self.assertEqual(GENERAL_CHANNEL, "geral")
        self.assertEqual(general_path(), GENERAL_PATH)
        self.assertEqual(GENERAL_PATH, "chat/general/messages")

    def test_read_query_reads_the_last_messages_by_push_id(self):
        query = read_query()
        self.assertEqual(query["orderBy"], '"$key"')
        self.assertEqual(query["limitToLast"], str(MAX_MESSAGES_SHOWN))
        self.assertEqual(read_query(5)["limitToLast"], "5")
        self.assertEqual(read_query(0)["limitToLast"], "1")


class ChatMessageTests(unittest.TestCase):
    def test_clean_message_strips_and_enforces_the_range(self):
        self.assertEqual(clean_message("  olá  "), "olá")
        with self.assertRaises(ValueError):
            clean_message("")
        with self.assertRaises(ValueError):
            clean_message("   ")
        with self.assertRaises(ValueError):
            clean_message("x" * (MAX_MESSAGE_LENGTH + 1))
        self.assertEqual(len(clean_message("x" * MAX_MESSAGE_LENGTH)), 500)
        with self.assertRaises(ValueError):
            clean_message(None)

    def test_message_fields_are_only_the_three_validated_ones(self):
        fields = message_fields("user-1", "olá")
        self.assertEqual(set(fields), {"from", "text", "createdAt"})
        self.assertEqual(fields["from"], "user-1")
        self.assertEqual(fields["text"], "olá")
        self.assertIn("T", fields["createdAt"])
        # No email is ever written into a message.
        self.assertNotIn("email", str(fields).lower())

    def test_parse_message_accepts_a_valid_message(self):
        parsed = parse_message(
            "-Npush1",
            {
                "from": "user-1",
                "text": "olá",
                "createdAt": "2026-12-11T10:00:00+00:00",
            },
        )
        self.assertEqual(parsed["pushId"], "-Npush1")
        self.assertEqual(parsed["from"], "user-1")
        self.assertEqual(parsed["text"], "olá")
        self.assertEqual(parsed["createdAt"], "2026-12-11T10:00:00+00:00")

    def test_parse_message_rejects_bad_shapes(self):
        self.assertIsNone(parse_message("", {"from": "u", "text": "x", "createdAt": "t"}))
        self.assertIsNone(parse_message("-N1", None))
        self.assertIsNone(parse_message("-N1", {"text": "x", "createdAt": "t"}))
        self.assertIsNone(
            parse_message(
                "-N1",
                {"from": "user-1", "text": "", "createdAt": "t"},
            )
        )
        self.assertIsNone(
            parse_message(
                "-N1",
                {
                    "from": "user-1",
                    "text": "x" * (MAX_MESSAGE_LENGTH + 1),
                    "createdAt": "t",
                },
            )
        )
        self.assertIsNone(
            parse_message(
                "-N1", {"from": "user-1", "text": "x"}
            )
        )
        # Extra fields are ignored, not a reason to drop the message.
        parsed = parse_message(
            "-N1",
            {
                "from": "user-1",
                "text": "x",
                "createdAt": "t",
                "extra": "ignored",
            },
        )
        self.assertIsNotNone(parsed)
        self.assertNotIn("extra", parsed)

    def test_parse_messages_sorts_by_push_id_and_skips_bad_ones(self):
        messages = parse_messages(
            {
                "-Npush2": {
                    "from": "user-2",
                    "text": "segunda",
                    "createdAt": "2026-12-11T10:01:00+00:00",
                },
                "-Npush1": {
                    "from": "user-1",
                    "text": "primeira",
                    "createdAt": "2026-12-11T10:00:00+00:00",
                },
                "-Npush3": {"from": "user-1", "text": ""},
            }
        )
        self.assertEqual(
            [message["text"] for message in messages],
            ["primeira", "segunda"],
        )
        self.assertEqual(parse_messages(None), [])
        self.assertEqual(parse_messages("not a dict"), [])


class ChatFormatTests(unittest.TestCase):
    def _message(self, sender, text, created_at="2026-12-11T10:05:00+00:00"):
        return {
            "pushId": "-N1",
            "from": sender,
            "text": text,
            "createdAt": created_at,
        }

    def test_format_marks_my_own_messages_as_tu(self):
        line = format_message(self._message("user-1", "olá"), "user-1")
        self.assertTrue(line.startswith("[10:05] tu: olá"))

    def test_format_uses_the_known_name_for_a_friend(self):
        line = format_message(
            self._message("user-2", "olá"),
            "user-1",
            {"user-2": "two@example.com"},
        )
        self.assertEqual(line, "[10:05] two@example.com: olá")

    def test_format_falls_back_to_the_shortened_uid(self):
        line = format_message(
            self._message("a-very-long-firebase-uid", "olá"), "user-1"
        )
        self.assertIn("a-very-long-…: olá", line)

    def test_format_without_a_readable_time_has_no_prefix(self):
        line = format_message(self._message("user-2", "olá", "not a time"), "user-1")
        self.assertEqual(line, "user-2: olá")

    def test_format_messages_joins_oldest_first(self):
        text = format_messages(
            [
                self._message("user-1", "um"),
                self._message("user-2", "dois"),
            ],
            "user-1",
        )
        self.assertEqual(text, "[10:05] tu: um\n[10:05] user-2: dois")

    def test_format_shows_the_profile_name_badge_and_color(self):
        premium = {
            "displayName": "Cao",
            "bio": "",
            "accentColor": "azul",
            "tier": "premium",
        }
        # The profile display name wins over the email, and a
        # Premium author gets the badge.
        line = format_message(
            self._message("user-2", "olá"),
            "user-1",
            {"user-2": "two@example.com"},
            {"user-2": premium},
        )
        self.assertEqual(line, "[10:05] Cao ★ Premium: olá")
        # The accent color only appears when ANSI is enabled.
        colored = format_message(
            self._message("user-2", "olá"),
            "user-1",
            None,
            {"user-2": premium},
            color_enabled=True,
        )
        self.assertIn("\033[38;5;", colored)
        self.assertIn("Cao ★ Premium", colored)
        self.assertTrue(colored.endswith("\033[0m: olá"))
        # Starter gets the name but no badge and no color.
        starter = {**premium, "tier": "starter"}
        line = format_message(
            self._message("user-2", "olá"),
            "user-1",
            None,
            {"user-2": starter},
            color_enabled=True,
        )
        self.assertEqual(line, "[10:05] Cao: olá")
        # My own premium profile colors "tu" too.
        mine = format_message(
            self._message("user-1", "olá"),
            "user-1",
            None,
            {"user-1": premium},
            color_enabled=True,
        )
        self.assertIn("tu ★ Premium", mine)
        # Without a profile the line is exactly as before.
        line = format_message(
            self._message("user-2", "olá"),
            "user-1",
            {"user-2": "two@example.com"},
            None,
            color_enabled=True,
        )
        self.assertEqual(line, "[10:05] two@example.com: olá")


class ChatCommandTests(unittest.TestCase):
    def setUp(self):
        from caoatrevido_os.commands import CommandEngine
        from caoatrevido_os.languages import translate

        self.engine = CommandEngine(
            is_admin=lambda: False,
            language_fn=lambda key, **values: translate(key, "pt", **values),
        )

    def test_chat_alone_shows_usage(self):
        result = self.engine.execute("chat")
        self.assertIsNone(result.action)
        self.assertIn("Uso: chat", result.output)

    def test_chat_general_reads_and_sends(self):
        result = self.engine.execute("chat geral")
        self.assertEqual(result.action, "chat:read:general")
        result = self.engine.execute("chat geral olá a todos")
        self.assertEqual(result.action, "chat:send:general:olá a todos")

    def test_chat_dm_reads_and_sends(self):
        result = self.engine.execute("chat guest-uid-2")
        self.assertEqual(result.action, "chat:read:dm:guest-uid-2")
        result = self.engine.execute("chat guest-uid-2 olá!")
        self.assertEqual(result.action, "chat:send:dm:guest-uid-2:olá!")
        # People are found by @nick; cli.py resolves it.
        result = self.engine.execute("chat @maria")
        self.assertEqual(result.action, "chat:read:dm:@maria")
        result = self.engine.execute("chat @maria olá!")
        self.assertEqual(result.action, "chat:send:dm:@maria:olá!")

    def test_chat_message_keeps_its_colons(self):
        result = self.engine.execute("chat guest-uid-2 olá: tudo bem?")
        self.assertEqual(
            result.action, "chat:send:dm:guest-uid-2:olá: tudo bem?"
        )

    def test_chat_rejects_bad_uids_and_bad_messages(self):
        result = self.engine.execute("chat bad-uid!")
        self.assertIsNone(result.action)
        self.assertIn("@nick", result.output)
        result = self.engine.execute("chat geral " + "x" * 501)
        self.assertIsNone(result.action)
        self.assertIn("1 a 500 caracteres", result.output)
        result = self.engine.execute("chat guest-uid-2 " + "x" * 501)
        self.assertIsNone(result.action)
        self.assertIn("1 a 500 caracteres", result.output)

    def test_chat_is_not_a_safe_command(self):
        self.assertNotIn("chat", self.engine.SAFE_COMMANDS)

    def test_chat_help_is_listed(self):
        result = self.engine.execute("help")
        self.assertIn("chat", result.output)


if __name__ == "__main__":
    unittest.main()
