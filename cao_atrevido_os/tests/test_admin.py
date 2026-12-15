"""Tests for the admin-only terminal (OS side).

The admin is Miguel's C_A Firebase account, identified by UID only.
These tests never use the real UID value from the repo in assertions
about other accounts: the admin constant is imported, and every other
UID is a made-up test value.
"""

import json
import tempfile
import unittest
import urllib.error
from io import BytesIO
from pathlib import Path
from unittest.mock import patch

from caoatrevido_os.admin import (
    ADMIN_UID,
    MAX_REPORTS,
    access_log_fields,
    auth_mode_login_approval,
    auth_mode_needs_approval,
    compute_premium_tier,
    directory_fields,
    format_friendship,
    format_presence,
    format_access_log,
    format_hack_warning,
    format_punishment,
    format_report,
    format_reports,
    is_admin_uid,
    is_valid_nick,
    is_valid_premium_uid,
    is_valid_punishment_reason,
    language_fields,
    login_approval_fields,
    nick_candidates,
    nick_fields,
    normalize_auth_mode,
    normalize_theme,
    notification_fields,
    notification_id,
    parse_access_log_document,
    parse_hack_warning_document,
    parse_linked_account_document,
    parse_login_approval_document,
    parse_auth_mode_setting,
    parse_login_approval_setting,
    parse_security_setting,
    parse_nick_document,
    parse_notification_document,
    parse_preferences_setting,
    parse_premium_document,
    parse_presence,
    parse_profile_document,
    presence_record,
    parse_punishment_document,
    parse_report_document,
    parse_rtdb_hack_warning,
    parse_rtdb_report,
    premium_grant_fields,
    profile_accent_hex,
    profile_badge,
    profile_display_name,
    profile_fields,
    punishment_fields,
    sanitize_nick_base,
)
from caoatrevido_os.cli import TerminalApp
from caoatrevido_os.commands import CommandEngine, CommandResult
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


class AdminModuleTests(unittest.TestCase):
    def test_only_the_admin_uid_is_admin(self):
        self.assertTrue(is_admin_uid(ADMIN_UID))
        self.assertTrue(ADMIN_UID)
        self.assertFalse(is_admin_uid("someone-else"))
        self.assertFalse(is_admin_uid(""))
        self.assertFalse(is_admin_uid(None))
        self.assertFalse(is_admin_uid(ADMIN_UID.upper()))

    def test_premium_uid_validation(self):
        self.assertTrue(is_valid_premium_uid("abc123"))
        self.assertTrue(is_valid_premium_uid("user-1_x"))
        self.assertFalse(is_valid_premium_uid(""))
        self.assertFalse(is_valid_premium_uid("uid/1"))
        self.assertFalse(is_valid_premium_uid("uid 1"))
        self.assertFalse(is_valid_premium_uid("uid:1"))
        self.assertFalse(is_valid_premium_uid("x" * 129))
        self.assertFalse(is_valid_premium_uid(None))
        self.assertFalse(is_valid_premium_uid(123))

    def test_premium_grant_fields_match_the_rules(self):
        fields = premium_grant_fields("plus", ADMIN_UID)
        # Exactly the four fields validPremiumGrant() validates.
        self.assertEqual(
            set(fields), {"level", "active", "grantedBy", "grantedAt"}
        )
        self.assertEqual(fields["level"], {"stringValue": "plus"})
        self.assertEqual(fields["active"], {"booleanValue": True})
        self.assertEqual(fields["grantedBy"], {"stringValue": ADMIN_UID})
        self.assertIn("timestampValue", fields["grantedAt"])

    def test_parse_premium_document(self):
        document = {
            "fields": {
                "level": {"stringValue": "premium"},
                "active": {"booleanValue": True},
                "grantedBy": {"stringValue": ADMIN_UID},
                "grantedAt": {"timestampValue": "2026-12-11T10:00:00Z"},
            }
        }
        parsed = parse_premium_document(document)
        self.assertEqual(parsed["level"], "premium")
        self.assertTrue(parsed["active"])
        self.assertEqual(parsed["grantedAt"], "2026-12-11T10:00:00Z")
        self.assertIsNone(parse_premium_document(None))
        self.assertIsNone(parse_premium_document({"fields": {}}))
        self.assertIsNone(
            parse_premium_document(
                {"fields": {"level": {"stringValue": "mega"}}}
            )
        )

    def test_compute_premium_tier_truth_table(self):
        # Free: nothing at all.
        self.assertEqual(compute_premium_tier(), "free")
        self.assertEqual(compute_premium_tier(verified_links=0), "free")
        # Starter: one verified link, or an active starter grant.
        self.assertEqual(
            compute_premium_tier(verified_links=1), "starter"
        )
        self.assertEqual(
            compute_premium_tier(
                grant={"level": "starter", "active": True}
            ),
            "starter",
        )
        # Premium: two verified links, or an active premium grant.
        self.assertEqual(
            compute_premium_tier(verified_links=2), "premium"
        )
        self.assertEqual(
            compute_premium_tier(
                grant={"level": "premium", "active": True}
            ),
            "premium",
        )
        # A grant beats fewer links; links beat a lower grant.
        self.assertEqual(
            compute_premium_tier(
                grant={"level": "starter", "active": True},
                verified_links=2,
            ),
            "premium",
        )
        self.assertEqual(
            compute_premium_tier(
                grant={"level": "premium", "active": True},
                verified_links=1,
            ),
            "premium",
        )
        # Plus: the admin, or an active plus grant (even with no links).
        self.assertEqual(compute_premium_tier(is_admin=True), "plus")
        self.assertEqual(
            compute_premium_tier(
                grant={"level": "plus", "active": True}
            ),
            "plus",
        )
        # An inactive grant counts for nothing.
        self.assertEqual(
            compute_premium_tier(
                grant={"level": "plus", "active": False}
            ),
            "free",
        )
        self.assertEqual(
            compute_premium_tier(
                grant={"level": "premium", "active": False},
                verified_links=1,
            ),
            "starter",
        )
        # An unknown grant level counts for nothing.
        self.assertEqual(
            compute_premium_tier(
                grant={"level": "mega", "active": True}
            ),
            "free",
        )

    def test_parse_linked_account_document(self):
        document = {
            "name": "projects/p/databases/(default)/documents/users/u-1/linkedAccounts/usc",
            "fields": {
                "verified": {"booleanValue": True},
                "uid": {"stringValue": "usc-uid"},
                "email": {"stringValue": "u@example.com"},
            },
        }
        parsed = parse_linked_account_document(document)
        self.assertEqual(parsed["provider"], "usc")
        self.assertTrue(parsed["verified"])
        self.assertEqual(parsed["uid"], "usc-uid")
        pixlet = {
            "name": "projects/p/databases/(default)/documents/users/u-1/linkedAccounts/pixlet",
            "fields": {"verified": {"booleanValue": False}},
        }
        self.assertEqual(
            parse_linked_account_document(pixlet)["provider"], "pixlet"
        )
        self.assertFalse(parse_linked_account_document(pixlet)["verified"])
        # Unknown providers and documents without a verified flag
        # are skipped, never trusted.
        unknown = dict(document)
        unknown["name"] = unknown["name"].replace("usc", "mojang")
        self.assertIsNone(parse_linked_account_document(unknown))
        self.assertIsNone(parse_linked_account_document({"fields": {}}))
        self.assertIsNone(parse_linked_account_document(None))

    def test_profile_fields_match_the_rules(self):
        fields = profile_fields("Cao", "Olá!", "azul", "premium", "cao")
        # The five original fields plus Batch B's minecraftName
        # and listed, sent with safe defaults already in Batch A
        # so profile saves survive the all-batch rules.
        self.assertEqual(
            set(fields),
            {
                "displayName",
                "bio",
                "accentColor",
                "tier",
                "nick",
                "minecraftName",
                "listed",
            },
        )
        self.assertEqual(fields["minecraftName"], {"stringValue": ""})
        self.assertEqual(fields["listed"], {"booleanValue": False})
        self.assertEqual(fields["displayName"], {"stringValue": "Cao"})
        self.assertEqual(fields["bio"], {"stringValue": "Olá!"})
        self.assertEqual(fields["accentColor"], {"stringValue": "azul"})
        self.assertEqual(fields["tier"], {"stringValue": "premium"})
        self.assertEqual(fields["nick"], {"stringValue": "cao"})
        # Unclaimed: the nick is present and empty, never missing.
        fields = profile_fields("Cao", "", "azul", "premium")
        self.assertEqual(fields["nick"], {"stringValue": ""})

    def test_parse_profile_document(self):
        document = {
            "fields": {
                "displayName": {"stringValue": "Cao"},
                "bio": {"stringValue": "Olá!"},
                "accentColor": {"stringValue": "azul"},
                "tier": {"stringValue": "premium"},
            }
        }
        parsed = parse_profile_document(document)
        self.assertEqual(parsed["displayName"], "Cao")
        self.assertEqual(parsed["bio"], "Olá!")
        self.assertEqual(parsed["accentColor"], "azul")
        self.assertEqual(parsed["tier"], "premium")
        # A profile written before the @nick existed has no nick
        # field and parses with nick "".
        self.assertEqual(parsed["nick"], "")
        # Batch B fields are optional in the rules: absent parses
        # as unset / not listed, present values round-trip.
        self.assertEqual(parsed["minecraftName"], "")
        self.assertFalse(parsed["listed"])
        with_nick = dict(document["fields"])
        with_nick["nick"] = {"stringValue": "cao_atrevido"}
        parsed = parse_profile_document({"fields": with_nick})
        self.assertEqual(parsed["nick"], "cao_atrevido")
        self.assertIsNone(parse_profile_document(None))
        self.assertIsNone(parse_profile_document({"fields": {}}))
        # An empty name, a too-long name, a too-long bio, a color
        # outside the fixed palette, an unknown tier, a nick
        # outside the registry format, or an extra field all make
        # the profile unusable — never half-valid.
        for bad in (
            {"displayName": {"stringValue": ""}},
            {"displayName": {"stringValue": "x" * 31}},
            {"bio": {"stringValue": "x" * 201}},
            {"accentColor": {"stringValue": "#ff0000"}},
            {"tier": {"stringValue": "mega"}},
            {"nick": {"stringValue": "Cao!"}},
            {"nick": {"stringValue": "ab"}},
            {"extra": {"stringValue": "nope"}},
        ):
            fields = dict(document["fields"])
            fields.update(bad)
            self.assertIsNone(
                parse_profile_document({"fields": fields}), bad
            )

    def test_batch_b_profile_and_theme_defaults(self):
        fields = profile_fields(
            "Cao",
            "",
            "azul",
            "premium",
            "cao",
            minecraft_name="Cao_Atrevido",
            listed=True,
        )
        self.assertEqual(
            fields["minecraftName"], {"stringValue": "Cao_Atrevido"}
        )
        self.assertEqual(fields["listed"], {"booleanValue": True})
        # An invalid Minecraft name is written as unset, never as
        # a value the rules would reject.
        fields = profile_fields(
            "Cao", "", "azul", "premium", "cao", minecraft_name="no!"
        )
        self.assertEqual(fields["minecraftName"], {"stringValue": ""})
        # Theme (Batch C) rides with language from Batch A on;
        # absent/invalid theme defaults to auto, never breaks.
        self.assertEqual(normalize_theme("dark"), "dark")
        self.assertEqual(normalize_theme("bogus"), "auto")
        self.assertEqual(normalize_theme(None), "auto")
        prefs = language_fields("en")
        self.assertEqual(prefs["language"], {"stringValue": "en"})
        self.assertEqual(prefs["theme"], {"stringValue": "auto"})
        parsed = parse_preferences_setting(
            {
                "fields": {
                    "language": {"stringValue": "en"},
                    "theme": {"stringValue": "light"},
                    "updatedAt": {"timestampValue": "2026-12-14T00:00:00Z"},
                }
            }
        )
        self.assertEqual(parsed, {"language": "en", "theme": "light"})
        parsed = parse_preferences_setting(
            {
                "fields": {
                    "language": {"stringValue": "pt"},
                    "updatedAt": {"timestampValue": "2026-12-14T00:00:00Z"},
                }
            }
        )
        self.assertEqual(parsed, {"language": "pt", "theme": "auto"})

    def test_group_message_notification_shape(self):
        self.assertEqual(
            notification_id("group_message", "user-1", "group_ABC-1"),
            "group_message_group_ABC-1",
        )
        fields = notification_fields(
            "group_message",
            "user-1",
            "maria",
            "Olá grupo",
            group_id="group_ABC-1",
            group_name="Amigos",
        )
        self.assertEqual(
            set(fields),
            {
                "type",
                "fromUid",
                "fromNick",
                "preview",
                "createdAt",
                "groupId",
                "groupName",
            },
        )
        document = {
            "name": (
                "projects/p/databases/(default)/documents/"
                "users/user-2/notifications/group_message_group_ABC-1"
            ),
            "fields": fields,
        }
        parsed = parse_notification_document(document)
        self.assertEqual(parsed["type"], "group_message")
        self.assertEqual(parsed["groupId"], "group_ABC-1")
        self.assertEqual(parsed["groupName"], "Amigos")
        self.assertEqual(parsed["preview"], "Olá grupo")
        # A DM entry carrying group fields is malformed.
        bad = notification_fields("message", "user-1", "maria", "Olá")
        bad["groupId"] = {"stringValue": "group_ABC-1"}
        self.assertIsNone(
            parse_notification_document(
                {
                    "name": (
                        "projects/p/databases/(default)/documents/"
                        "users/user-2/notifications/message_user-1"
                    ),
                    "fields": bad,
                }
            )
        )
        with self.assertRaises(ValueError):
            notification_fields("group_message", "user-1", "", "Olá")

    def test_nick_format_sanitize_and_candidates(self):
        self.assertTrue(is_valid_nick("cao_atrevido"))
        self.assertTrue(is_valid_nick("a1_"))
        for bad in ("", "ab", "Cao", "cao!", "x" * 21, None, 3):
            self.assertFalse(is_valid_nick(bad), bad)
        # The site assigns the nick: generated from the display
        # name or email, sanitized to the registry format.
        self.assertEqual(sanitize_nick_base("Cao Atrevido"), "cao_atrevido")
        self.assertEqual(sanitize_nick_base("José Ávila"), "jose_avila")
        self.assertEqual(sanitize_nick_base("maria.silva"), "maria_silva")
        self.assertEqual(sanitize_nick_base(""), "utilizador")
        self.assertEqual(sanitize_nick_base("!!!"), "utilizador")
        self.assertTrue(is_valid_nick(sanitize_nick_base("ab")))
        self.assertTrue(is_valid_nick(sanitize_nick_base("x" * 40)))
        # Uniquified with a numeric suffix, always in format.
        candidates = nick_candidates("cao")
        self.assertEqual(
            [next(candidates) for _ in range(3)], ["cao", "cao2", "cao3"]
        )
        long_base = "x" * 20
        candidates = nick_candidates(long_base)
        next(candidates)
        second = next(candidates)
        self.assertTrue(is_valid_nick(second), second)
        self.assertTrue(second.endswith("2"))

    def test_nick_fields_and_parse(self):
        fields = nick_fields("uid-9")
        self.assertEqual(set(fields), {"uid", "createdAt"})
        self.assertEqual(fields["uid"], {"stringValue": "uid-9"})
        document = {
            "name": "projects/p/databases/(default)/documents/nicks/cao",
            "fields": {"uid": {"stringValue": "uid-9"}},
        }
        self.assertEqual(
            parse_nick_document(document), {"nick": "cao", "uid": "uid-9"}
        )
        self.assertIsNone(parse_nick_document(None))
        self.assertIsNone(parse_nick_document({"fields": {}}))
        bad = dict(document, fields={"uid": {"stringValue": "bad/uid"}})
        self.assertIsNone(parse_nick_document(bad))

    def test_profile_display_name_badge_and_accent(self):
        premium = {
            "displayName": "Cao",
            "bio": "",
            "accentColor": "azul",
            "tier": "premium",
        }
        self.assertEqual(
            profile_display_name(premium, "u@example.com"), "Cao"
        )
        self.assertEqual(
            profile_display_name(None, "u@example.com"), "u@example.com"
        )
        self.assertEqual(
            profile_display_name({"displayName": "  "}, "fallback"),
            "fallback",
        )
        # The badge is a Premium/Plus perk: Starter and free get none.
        self.assertEqual(profile_badge("premium"), "★ Premium")
        self.assertEqual(profile_badge("plus"), "★ Premium Plus")
        self.assertEqual(profile_badge("starter"), "")
        self.assertEqual(profile_badge("free"), "")
        # The accent hex is only applied for Premium and Plus: a
        # Starter profile may name a color, but it is ignored until
        # the tier qualifies.
        self.assertEqual(profile_accent_hex(premium), "#3478f6")
        self.assertEqual(
            profile_accent_hex({**premium, "tier": "plus"}), "#3478f6"
        )
        self.assertIsNone(
            profile_accent_hex({**premium, "tier": "starter"})
        )
        self.assertIsNone(profile_accent_hex(None))

    def test_parse_report_document_takes_uid_from_the_path(self):
        document = {
            "name": "projects/p/databases/(default)/documents/users/reporter-1/reports/r1",
            "fields": {
                "pageId": {"stringValue": "instalar"},
                "email": {"stringValue": "r@example.com"},
                "message": {"stringValue": "O passo 2 falhou."},
                "createdAt": {"timestampValue": "2026-12-11T10:00:00Z"},
            },
        }
        parsed = parse_report_document(document)
        self.assertEqual(parsed["uid"], "reporter-1")
        self.assertEqual(parsed["reportId"], "r1")
        self.assertEqual(parsed["pageId"], "instalar")
        self.assertEqual(parsed["message"], "O passo 2 falhou.")
        self.assertIsNone(parse_report_document(None))
        self.assertIsNone(parse_report_document({"name": "no-reports-here"}))
        self.assertIsNone(parse_report_document({"fields": {}}))

    def test_parse_rtdb_report_keeps_the_firestore_shape(self):
        data = {
            "uid": "reporter-1",
            "pageId": "instalar",
            "email": "r@example.com",
            "message": "O passo 2 falhou.",
            "createdAt": "2026-12-11T10:00:00+00:00",
        }
        parsed = parse_rtdb_report("-push-id", data)
        self.assertEqual(parsed["uid"], "reporter-1")
        self.assertEqual(parsed["reportId"], "-push-id")
        self.assertEqual(parsed["pageId"], "instalar")
        self.assertEqual(parsed["message"], "O passo 2 falhou.")
        self.assertIsNone(parse_rtdb_report("-push-id", None))
        self.assertIsNone(parse_rtdb_report("", data))
        self.assertIsNone(
            parse_rtdb_report(
                "-push-id", {**data, "message": "curto"}
            )
        )
        self.assertIsNone(
            parse_rtdb_report("-push-id", {**data, "pageId": 7})
        )

    def test_format_report_truncates_long_messages(self):
        report = {
            "pageId": "instalar",
            "email": "r@example.com",
            "message": "x" * 500,
            "createdAt": "2026-12-11T10:00:00Z",
        }
        text = format_report(report)
        self.assertIn("instalar · r@example.com · 2026-12-11 10:00", text)
        self.assertIn("…", text)
        self.assertLess(len(text), 300)
        self.assertEqual(
            format_reports([report, report]).count("instalar ·"), 2
        )

    def test_access_log_fields_match_the_rules(self):
        fields = access_log_fields("device-1", "password")
        self.assertEqual(
            set(fields), {"createdAt", "deviceId", "method", "result"}
        )
        self.assertEqual(fields["method"], {"stringValue": "password"})
        self.assertEqual(fields["result"], {"stringValue": "ok"})
        self.assertIn("timestampValue", fields["createdAt"])

    def test_parse_access_log_document_takes_uid_from_the_path(self):
        document = {
            "name": "projects/p/databases/(default)/documents/users/user-1/accessLog/e1",
            "fields": {
                "createdAt": {"timestampValue": "2026-12-11T10:00:00Z"},
                "deviceId": {"stringValue": "device-abcdef"},
                "method": {"stringValue": "password"},
                "result": {"stringValue": "ok"},
            },
        }
        parsed = parse_access_log_document(document)
        self.assertEqual(parsed["uid"], "user-1")
        self.assertEqual(parsed["entryId"], "e1")
        self.assertEqual(parsed["deviceId"], "device-abcdef")
        self.assertEqual(parsed["method"], "password")
        self.assertIsNone(parse_access_log_document(None))
        self.assertIsNone(parse_access_log_document({"name": "no-access-log"}))
        # A method the rules would never allow is rejected.
        bad = dict(document)
        bad["fields"] = dict(document["fields"])
        bad["fields"]["method"] = {"stringValue": "magic-link"}
        self.assertIsNone(parse_access_log_document(bad))

    def test_format_access_log_truncates_long_device_ids(self):
        entry = {
            "deviceId": "device-abcdefghijklmnopqrstuvwxyz",
            "method": "password",
            "result": "ok",
            "createdAt": "2026-12-11T10:00:00Z",
        }
        text = format_access_log([entry])
        self.assertIn("2026-12-11 10:00 · device-abcde… · password · ok", text)

    def test_login_approval_fields_match_the_rules(self):
        fields = login_approval_fields("device-1", "Test PC (Linux)")
        self.assertEqual(
            set(fields), {"deviceId", "deviceName", "source", "createdAt", "status"}
        )
        self.assertEqual(fields["status"], {"stringValue": "pending"})
        self.assertEqual(fields["source"], {"stringValue": "os"})
        self.assertEqual(
            fields["deviceName"], {"stringValue": "Test PC (Linux)"}
        )
        self.assertIn("timestampValue", fields["createdAt"])
        unlock = login_approval_fields(
            "device-1", "Test PC (Linux)", "unlock"
        )
        self.assertEqual(unlock["source"], {"stringValue": "unlock"})
        bogus = login_approval_fields("device-1", "Test PC", "bogus")
        self.assertEqual(bogus["source"], {"stringValue": "os"})

    def test_parse_login_approval_document_takes_ids_from_the_path(self):
        document = {
            "name": "projects/p/databases/(default)/documents/users/user-1/loginApprovals/abc123",
            "fields": {
                "deviceId": {"stringValue": "device-1"},
                "deviceName": {"stringValue": "Test PC"},
                "createdAt": {"timestampValue": "2026-12-11T10:00:00Z"},
                "status": {"stringValue": "approved"},
                "decidedAt": {"timestampValue": "2026-12-11T10:00:30Z"},
            },
        }
        parsed = parse_login_approval_document(document)
        self.assertEqual(parsed["uid"], "user-1")
        self.assertEqual(parsed["requestId"], "abc123")
        self.assertEqual(parsed["status"], "approved")
        self.assertEqual(parsed["deviceName"], "Test PC")
        self.assertIsNone(parse_login_approval_document(None))
        self.assertIsNone(parse_login_approval_document({"name": "nope"}))
        bad = dict(document)
        bad["fields"] = dict(document["fields"])
        bad["fields"]["status"] = {"stringValue": "maybe"}
        self.assertIsNone(parse_login_approval_document(bad))

    def test_parse_login_approval_setting(self):
        self.assertIs(
            parse_login_approval_setting(
                {"fields": {"loginApproval": {"booleanValue": True}}}
            ),
            True,
        )
        self.assertIs(
            parse_login_approval_setting(
                {"fields": {"loginApproval": {"booleanValue": False}}}
            ),
            False,
        )
        self.assertIsNone(parse_login_approval_setting({"fields": {}}))
        self.assertIsNone(parse_login_approval_setting(None))

    def test_auth_modes_legacy_and_approval_only(self):
        self.assertEqual(normalize_auth_mode({}), "password")
        self.assertEqual(
            normalize_auth_mode({"loginApproval": True}),
            "password-approval",
        )
        self.assertEqual(
            normalize_auth_mode({"authMode": "approval-only"}),
            "approval-only",
        )
        self.assertEqual(
            normalize_auth_mode({"authMode": "bogus"}), "password"
        )
        self.assertFalse(auth_mode_login_approval("password"))
        self.assertTrue(auth_mode_login_approval("approval-only"))
        self.assertFalse(auth_mode_needs_approval("password", False))
        self.assertTrue(
            auth_mode_needs_approval("password-approval", True)
        )
        self.assertTrue(auth_mode_needs_approval("approval-only", False))
        self.assertFalse(auth_mode_needs_approval("approval-only", True))
        document = {
            "fields": {
                "loginApproval": {"booleanValue": True},
                "authMode": {"stringValue": "approval-only"},
            }
        }
        self.assertEqual(
            parse_security_setting(document),
            {"loginApproval": True, "authMode": "approval-only"},
        )
        self.assertEqual(
            parse_auth_mode_setting(document), "approval-only"
        )
        legacy = {"fields": {"loginApproval": {"booleanValue": True}}}
        self.assertEqual(
            parse_auth_mode_setting(legacy), "password-approval"
        )

    def test_punishment_fields_match_the_rules(self):
        fields = punishment_fields("suspend", "mau comportamento", "admin-uid")
        self.assertEqual(
            set(fields),
            {"type", "reason", "issuedBy", "issuedAt", "active"},
        )
        self.assertEqual(fields["type"], {"stringValue": "suspend"})
        self.assertEqual(
            fields["reason"], {"stringValue": "mau comportamento"}
        )
        self.assertEqual(fields["issuedBy"], {"stringValue": "admin-uid"})
        self.assertEqual(fields["active"], {"booleanValue": True})
        self.assertIn("timestampValue", fields["issuedAt"])
        # No expiry: the record has exactly these five fields.
        self.assertNotIn("expiresAt", fields)

    def test_punishment_reason_validation(self):
        self.assertTrue(is_valid_punishment_reason("mau comportamento"))
        self.assertFalse(is_valid_punishment_reason("ok"))
        self.assertFalse(is_valid_punishment_reason("  "))
        self.assertFalse(is_valid_punishment_reason("x" * 501))
        self.assertTrue(is_valid_punishment_reason("x" * 500))
        self.assertFalse(is_valid_punishment_reason(123))

    def test_parse_punishment_document_takes_uid_from_the_path(self):
        document = {
            "name": "projects/p/databases/(default)/documents/punishments/user-1",
            "fields": {
                "type": {"stringValue": "ban"},
                "reason": {"stringValue": "conta banida"},
                "issuedBy": {"stringValue": "admin-uid"},
                "issuedAt": {"timestampValue": "2026-12-11T10:00:00Z"},
                "active": {"booleanValue": True},
            },
        }
        parsed = parse_punishment_document(document)
        self.assertEqual(parsed["uid"], "user-1")
        self.assertEqual(parsed["type"], "ban")
        self.assertEqual(parsed["reason"], "conta banida")
        self.assertTrue(parsed["active"])
        self.assertIsNone(parse_punishment_document(None))
        self.assertIsNone(parse_punishment_document({"name": "nope"}))
        bad = dict(document)
        bad["fields"] = dict(document["fields"])
        bad["fields"]["type"] = {"stringValue": "mega"}
        self.assertIsNone(parse_punishment_document(bad))
        wrong_shape = dict(document)
        wrong_shape["fields"] = dict(document["fields"])
        wrong_shape["fields"]["extra"] = {"stringValue": "nope"}
        self.assertIsNone(parse_punishment_document(wrong_shape))

    def test_format_punishment_shows_reason_and_level(self):
        record = {
            "uid": "user-1",
            "type": "suspend",
            "reason": "mau comportamento",
            "issuedBy": "admin-uid",
            "issuedAt": "2026-12-11T10:00:00Z",
            "active": True,
        }
        text = format_punishment(record)
        self.assertIn("user-1", text)
        self.assertIn("suspensão", text)
        self.assertIn("mau comportamento", text)
        self.assertIn("ativa", text)

    def test_parse_hack_warning_document_takes_ids_from_the_path(self):
        document = {
            "name": "projects/p/databases/(default)/documents/users/user-1/hackWarnings/abc123",
            "fields": {
                "targetUid": {"stringValue": "user-2"},
                "message": {"stringValue": "A minha conta foi atacada."},
                "email": {"stringValue": "user@example.com"},
                "createdAt": {"timestampValue": "2026-12-11T10:00:00Z"},
            },
        }
        parsed = parse_hack_warning_document(document)
        self.assertEqual(parsed["reporterUid"], "user-1")
        self.assertEqual(parsed["warningId"], "abc123")
        self.assertEqual(parsed["targetUid"], "user-2")
        self.assertEqual(parsed["message"], "A minha conta foi atacada.")
        self.assertIsNone(parse_hack_warning_document(None))
        self.assertIsNone(parse_hack_warning_document({"name": "nope"}))

    def test_parse_rtdb_hack_warning_keeps_the_firestore_shape(self):
        data = {
            "uid": "user-1",
            "targetUid": "user-2",
            "message": "A minha conta foi atacada.",
            "email": "user@example.com",
            "createdAt": "2026-12-11T10:00:00+00:00",
        }
        parsed = parse_rtdb_hack_warning("-push-id", data)
        self.assertEqual(parsed["reporterUid"], "user-1")
        self.assertEqual(parsed["warningId"], "-push-id")
        self.assertEqual(parsed["targetUid"], "user-2")
        self.assertEqual(parsed["message"], "A minha conta foi atacada.")
        # targetUid is optional: a warning about one's own account
        # may leave it out entirely.
        self.assertEqual(
            parse_rtdb_hack_warning("-push-id", {k: v for k, v in data.items() if k != "targetUid"})["targetUid"],
            "",
        )
        self.assertIsNone(parse_rtdb_hack_warning("-push-id", None))
        self.assertIsNone(
            parse_rtdb_hack_warning(
                "-push-id", {**data, "message": "x" * 1001}
            )
        )

    def test_format_hack_warning_truncates_long_messages(self):
        record = {
            "reporterUid": "user-1",
            "warningId": "abc123",
            "targetUid": "",
            "message": "x" * 500,
            "email": "user@example.com",
            "createdAt": "2026-12-11T10:00:00Z",
        }
        text = format_hack_warning(record)
        self.assertIn("a minha conta", text)
        self.assertIn("user@example.com", text)
        self.assertTrue(len(text) < 500, text)


class AdminEngineTests(unittest.TestCase):
    def test_non_admin_gets_a_refusal_and_no_admin_help(self):
        engine = CommandEngine(is_admin=lambda: False)
        self.assertIn(
            "só para o administrador",
            engine.execute("admin").output,
        )
        self.assertIn(
            "só para o administrador",
            engine.execute("admin premium show uid-1").output,
        )
        self.assertNotIn("admin", engine.execute("help").output)
        self.assertIn(
            "Comando desconhecido",
            engine.execute("help admin").output,
        )

    def test_non_admin_never_gets_an_admin_action(self):
        engine = CommandEngine(is_admin=lambda: False)
        for command in (
            "admin",
            "admin status",
            "admin reports",
            "admin premium grant uid-1 plus",
            "admin premium revoke uid-1",
            "admin premium show uid-1",
            "admin warnings",
            "admin punish uid-1 warn motivo",
            "admin unpunish uid-1",
            "admin punishments",
            "admin punishments uid-1",
        ):
            self.assertIsNone(engine.execute(command).action, command)

    def test_admin_help_lists_the_admin_commands(self):
        engine = CommandEngine(is_admin=lambda: True)
        output = engine.execute("help").output
        for marker in (
            "admin premium grant",
            "admin premium revoke",
            "admin premium show",
            "admin reports",
            "admin warnings",
            "admin punish",
            "admin unpunish",
            "admin punishments",
        ):
            self.assertIn(marker, output)
        self.assertIn("premium grant", engine.execute("admin help").output)

    def test_admin_commands_produce_actions(self):
        engine = CommandEngine(is_admin=lambda: True)
        self.assertEqual(engine.execute("admin").action, "admin:status")
        self.assertEqual(
            engine.execute("admin status").action, "admin:status"
        )
        self.assertEqual(
            engine.execute("admin reports").action, "admin:reports"
        )
        self.assertEqual(
            engine.execute("admin premium grant uid-1 plus").action,
            "admin:premium:grant:uid-1:plus",
        )
        self.assertEqual(
            engine.execute("admin premium revoke uid-1").action,
            "admin:premium:revoke:uid-1",
        )
        self.assertEqual(
            engine.execute("admin premium show uid-1").action,
            "admin:premium:show:uid-1",
        )
        self.assertEqual(
            engine.execute("admin warnings").action, "admin:warnings"
        )
        self.assertEqual(
            engine.execute("admin punish uid-1 warn mau comportamento").action,
            "admin:punish:uid-1:warn:mau comportamento",
        )
        self.assertEqual(
            engine.execute("admin unpunish uid-1").action,
            "admin:unpunish:uid-1",
        )
        self.assertEqual(
            engine.execute("admin punishments").action, "admin:punishments"
        )
        self.assertEqual(
            engine.execute("admin punishments uid-1").action,
            "admin:punishments:uid-1",
        )
        # People are found by @nick in the admin terminal too; the
        # engine passes it through and cli.py resolves it.
        self.assertEqual(
            engine.execute("admin premium grant @maria plus").action,
            "admin:premium:grant:@maria:plus",
        )
        self.assertEqual(
            engine.execute("admin punish @maria warn mau comportamento").action,
            "admin:punish:@maria:warn:mau comportamento",
        )
        self.assertEqual(
            engine.execute("admin accesslog @maria").action,
            "admin:accesslog:@maria",
        )
        self.assertIsNone(
            engine.execute("admin premium grant @ab plus").action
        )

    def test_admin_punish_rejects_bad_type_reason_and_uid(self):
        engine = CommandEngine(is_admin=lambda: True)
        result = engine.execute("admin punish uid-1 mega motivo")
        self.assertIn("Tipo inválido", result.output)
        self.assertIsNone(result.action)
        result = engine.execute("admin punish uid/1 warn motivo")
        self.assertIn("@nick", result.output)
        self.assertIsNone(result.action)
        result = engine.execute("admin punish uid-1 warn ok")
        self.assertIn("3 a 500", result.output)
        self.assertIsNone(result.action)
        result = engine.execute("admin punish uid-1 warn")
        self.assertIn("Uso:", result.output)
        self.assertIsNone(result.action)
        result = engine.execute("admin unpunish uid/1")
        self.assertIn("@nick", result.output)
        self.assertIsNone(result.action)
        result = engine.execute("admin punishments uid/1")
        self.assertIn("@nick", result.output)
        self.assertIsNone(result.action)

    def test_admin_rejects_bad_level_and_bad_uid_without_an_action(self):
        engine = CommandEngine(is_admin=lambda: True)
        result = engine.execute("admin premium grant uid-1 mega")
        self.assertIn("Nível inválido", result.output)
        self.assertIsNone(result.action)
        result = engine.execute("admin premium grant uid/1 plus")
        self.assertIn("@nick", result.output)
        self.assertIsNone(result.action)
        result = engine.execute("admin premium show uid/1")
        self.assertIn("@nick", result.output)
        self.assertIsNone(result.action)
        result = engine.execute("admin premium grant uid-1")
        self.assertIn("Uso:", result.output)
        self.assertIsNone(result.action)
        result = engine.execute("admin bogus")
        self.assertIn("Subcomando admin desconhecido", result.output)
        self.assertIsNone(result.action)

    def test_admin_is_blocked_in_safety_mode(self):
        engine = CommandEngine(is_admin=lambda: True)
        result = engine.execute("admin status", safe_mode=True)
        self.assertIn("Modo de segurança ativo", result.output)
        self.assertIsNone(result.action)


class FakeAdminClient:
    """A Firebase client for admin-terminal tests (admin or not)."""

    def __init__(self, local_id, grants=None, reports=None, fail=None):
        self.is_authenticated = True
        self.email = "admin@example.com"
        self.local_id = local_id
        self.grants = dict(grants or {})
        self.reports = list(reports or [])
        self.fail = fail
        self.set_calls = []
        self.deleted = []
        self.get_calls = []
        self.nicks = {"maria": "uid-9"}

    def get_premium(self, uid):
        self.get_calls.append(uid)
        if self.fail is not None:
            raise self.fail
        return self.grants.get(uid)

    def set_premium(self, uid, level, granted_by):
        if self.fail is not None:
            raise self.fail
        self.set_calls.append((uid, level, granted_by))
        self.grants[uid] = {
            "level": level,
            "active": True,
            "grantedAt": "2026-12-11T10:00:00Z",
        }

    def delete_premium(self, uid):
        if self.fail is not None:
            raise self.fail
        self.deleted.append(uid)
        return self.grants.pop(uid, None) is not None

    def list_reports(self):
        if self.fail is not None:
            raise self.fail
        return list(self.reports)

    def resolve_nick(self, nick):
        return self.nicks.get(nick)


class AdminTerminalAppTests(unittest.TestCase):
    def _app(self, client):
        output = []
        app = TerminalApp(
            project_root=Path(tempfile.mkdtemp()),
            output_fn=output.append,
            firebase_client=client,
        )
        app.current_user_email = client.email
        app.current_user_id = client.local_id
        return app, output

    def test_non_admin_perform_action_refuses_without_calling(self):
        client = FakeAdminClient("someone-else")
        app, output = self._app(client)
        self.assertTrue(
            app.perform_action(
                CommandResult("", action="admin:premium:grant:uid-1:plus"),
                "user",
            )
        )
        self.assertIn("só para o administrador", "\n".join(output))
        self.assertEqual(client.set_calls, [])

    def test_admin_grant_revoke_and_show(self):
        client = FakeAdminClient(ADMIN_UID)
        app, output = self._app(client)
        self.assertTrue(
            app.perform_action(
                CommandResult("", action="admin:premium:grant:uid-9:plus"),
                "user",
            )
        )
        self.assertEqual(client.set_calls, [("uid-9", "plus", ADMIN_UID)])
        self.assertIn("Premium Plus atribuído a uid-9", "\n".join(output))
        output.clear()
        self.assertTrue(
            app.perform_action(
                CommandResult("", action="admin:premium:show:uid-9"), "user"
            )
        )
        self.assertIn("Premium de uid-9: Premium Plus, ativo", "\n".join(output))
        output.clear()
        self.assertTrue(
            app.perform_action(
                CommandResult("", action="admin:premium:revoke:uid-9"),
                "user",
            )
        )
        self.assertEqual(client.deleted, ["uid-9"])
        self.assertIn("Premium removido de uid-9", "\n".join(output))

    def test_admin_grant_by_nick_resolves_first(self):
        client = FakeAdminClient(ADMIN_UID)
        app, output = self._app(client)
        app.perform_action(
            CommandResult("", action="admin:premium:grant:@maria:plus"),
            "user",
        )
        self.assertEqual(client.set_calls, [("uid-9", "plus", ADMIN_UID)])
        # An unknown @nick is an honest not-found, never a guess.
        output.clear()
        app.perform_action(
            CommandResult("", action="admin:premium:grant:@ninguem:plus"),
            "user",
        )
        self.assertEqual(len(client.set_calls), 1)
        self.assertIn("Não encontrei ninguém", "\n".join(output))

    def test_admin_show_without_a_grant_and_revoke_without_a_grant(self):
        client = FakeAdminClient(ADMIN_UID)
        app, output = self._app(client)
        app.perform_action(
            CommandResult("", action="admin:premium:show:uid-9"), "user"
        )
        self.assertIn("Sem registo premium para uid-9", "\n".join(output))
        output.clear()
        app.perform_action(
            CommandResult("", action="admin:premium:revoke:uid-9"), "user"
        )
        self.assertIn("Não havia registo premium para uid-9", "\n".join(output))

    def test_admin_action_revalidates_uid_and_level(self):
        client = FakeAdminClient(ADMIN_UID)
        app, output = self._app(client)
        app.perform_action(
            CommandResult("", action="admin:premium:grant:bad/uid:plus"),
            "user",
        )
        self.assertEqual(client.set_calls, [])
        self.assertIn("Uso: admin premium grant", "\n".join(output))
        app.perform_action(
            CommandResult("", action="admin:premium:grant:uid-1:mega"),
            "user",
        )
        self.assertEqual(client.set_calls, [])

    def test_admin_status_shows_account_device_and_premium(self):
        client = FakeAdminClient(
            ADMIN_UID,
            grants={ADMIN_UID: {"level": "plus", "active": True, "grantedAt": ""}},
        )
        app, output = self._app(client)
        app.perform_action(CommandResult("", action="admin:status"), "user")
        text = "\n".join(output)
        self.assertIn("Terminal de administração", text)
        self.assertIn("Conta: admin@example.com", text)
        self.assertIn("Admin: sim", text)
        self.assertIn("Dispositivo:", text)
        self.assertIn("Premium: Premium Plus (ativo)", text)
        # The UID value itself is never printed in admin output.
        self.assertNotIn(ADMIN_UID, text)

    def test_admin_reports_lists_newest_first(self):
        reports = [
            {
                "pageId": "instalar",
                "email": "a@example.com",
                "message": "Passo 2 falhou.",
                "createdAt": "2026-12-11T10:00:00Z",
            },
            {
                "pageId": "terminal",
                "email": "b@example.com",
                "message": "Falta um exemplo.",
                "createdAt": "2026-12-10T09:00:00Z",
            },
        ]
        client = FakeAdminClient(ADMIN_UID, reports=reports)
        app, output = self._app(client)
        app.perform_action(CommandResult("", action="admin:reports"), "user")
        text = "\n".join(output)
        self.assertIn("Reports da wiki (2)", text)
        self.assertIn("instalar · a@example.com", text)
        self.assertIn("Passo 2 falhou.", text)
        client.reports = []
        output.clear()
        app.perform_action(CommandResult("", action="admin:reports"), "user")
        self.assertIn("Ainda não há reports", "\n".join(output))

    def test_admin_failure_never_crashes_the_terminal(self):
        client = FakeAdminClient(
            ADMIN_UID, fail=FirebaseError("HTTP 403: recusado")
        )
        app, output = self._app(client)
        self.assertTrue(
            app.perform_action(
                CommandResult("", action="admin:premium:grant:uid-1:plus"),
                "user",
            )
        )
        self.assertIn("Não foi possível atribuir premium", "\n".join(output))
        output.clear()
        self.assertTrue(
            app.perform_action(CommandResult("", action="admin:reports"), "user")
        )
        self.assertIn("Não foi possível carregar os reports", "\n".join(output))


class PremiumClientTests(unittest.TestCase):
    def make_client(self, directory):
        config_path = Path(directory) / "firebase_config.json"
        config_path.write_text(
            json.dumps({"apiKey": "public-key", "projectId": "test-project"}),
            encoding="utf-8",
        )
        return FirebaseClient(config_path)

    def _authed_client(self, directory):
        client = self.make_client(directory)
        client.id_token = "id-token"
        client.local_id = ADMIN_UID
        return client

    @patch("urllib.request.urlopen")
    def test_get_premium_parses_the_grant_and_404_is_none(self, urlopen):
        urlopen.return_value = FakeResponse(
            json.dumps(
                {
                    "fields": {
                        "level": {"stringValue": "plus"},
                        "active": {"booleanValue": True},
                        "grantedBy": {"stringValue": ADMIN_UID},
                        "grantedAt": {
                            "timestampValue": "2026-12-11T10:00:00Z"
                        },
                    }
                }
            ).encode("utf-8")
        )
        with tempfile.TemporaryDirectory() as directory:
            client = self._authed_client(directory)
            grant = client.get_premium("uid-9")
            self.assertEqual(grant["level"], "plus")
            self.assertTrue(grant["active"])
            self.assertIn("/premium/uid-9", urlopen.call_args.args[0].full_url)
        urlopen.side_effect = urllib.error.HTTPError(
            "https://firestore.googleapis.com/v1/x",
            404,
            "NOT_FOUND",
            {},
            BytesIO(b"{}"),
        )
        with tempfile.TemporaryDirectory() as directory:
            client = self._authed_client(directory)
            self.assertIsNone(client.get_premium("uid-9"))

    @patch("urllib.request.urlopen")
    def test_set_premium_patches_exactly_the_four_rule_fields(
        self, urlopen
    ):
        urlopen.return_value = FakeResponse(b"{}")
        with tempfile.TemporaryDirectory() as directory:
            client = self._authed_client(directory)
            client.set_premium("uid-9", "starter", ADMIN_UID)
            request = urlopen.call_args.args[0]
            self.assertEqual(request.get_method(), "PATCH")
            self.assertIn("/premium/uid-9", request.full_url)
            for field in ("level", "active", "grantedBy", "grantedAt"):
                self.assertIn(
                    "updateMask.fieldPaths=" + field, request.full_url
                )
            body = json.loads(request.data.decode("utf-8"))
            self.assertEqual(set(body["fields"]), {"level", "active", "grantedBy", "grantedAt"})
            self.assertEqual(body["fields"]["level"], {"stringValue": "starter"})
            self.assertEqual(body["fields"]["active"], {"booleanValue": True})

    @patch("urllib.request.urlopen")
    def test_delete_premium_returns_false_on_404(self, urlopen):
        urlopen.return_value = FakeResponse(b"{}")
        with tempfile.TemporaryDirectory() as directory:
            client = self._authed_client(directory)
            self.assertTrue(client.delete_premium("uid-9"))
            self.assertEqual(
                urlopen.call_args.args[0].get_method(), "DELETE"
            )
        urlopen.side_effect = urllib.error.HTTPError(
            "https://firestore.googleapis.com/v1/x",
            404,
            "NOT_FOUND",
            {},
            BytesIO(b"{}"),
        )
        with tempfile.TemporaryDirectory() as directory:
            client = self._authed_client(directory)
            self.assertFalse(client.delete_premium("uid-9"))

    @patch("urllib.request.urlopen")
    def test_get_linked_accounts_lists_verified_links(self, urlopen):
        urlopen.return_value = FakeResponse(
            json.dumps(
                {
                    "documents": [
                        {
                            "name": "projects/p/databases/(default)/documents/users/uid-9/linkedAccounts/usc",
                            "fields": {
                                "verified": {"booleanValue": True},
                                "uid": {"stringValue": "usc-uid"},
                            },
                        },
                        {
                            "name": "projects/p/databases/(default)/documents/users/uid-9/linkedAccounts/pixlet",
                            "fields": {
                                "verified": {"booleanValue": False},
                            },
                        },
                        {
                            "name": "projects/p/databases/(default)/documents/users/uid-9/linkedAccounts/mojang",
                            "fields": {
                                "verified": {"booleanValue": True},
                            },
                        },
                    ]
                }
            ).encode("utf-8")
        )
        with tempfile.TemporaryDirectory() as directory:
            client = self._authed_client(directory)
            linked = client.get_linked_accounts("uid-9")
            # Only the two known providers, in document order.
            self.assertEqual(
                [(item["provider"], item["verified"]) for item in linked],
                [("usc", True), ("pixlet", False)],
            )
            self.assertIn(
                "/users/uid-9/linkedAccounts",
                urlopen.call_args.args[0].full_url,
            )

    @patch("urllib.request.urlopen")
    def test_get_profile_parses_and_404_is_none(self, urlopen):
        urlopen.return_value = FakeResponse(
            json.dumps(
                {
                    "fields": {
                        "displayName": {"stringValue": "Cao"},
                        "bio": {"stringValue": "Olá!"},
                        "accentColor": {"stringValue": "azul"},
                        "tier": {"stringValue": "premium"},
                    }
                }
            ).encode("utf-8")
        )
        with tempfile.TemporaryDirectory() as directory:
            client = self._authed_client(directory)
            profile = client.get_profile("uid-9")
            self.assertEqual(profile["displayName"], "Cao")
            self.assertEqual(profile["accentColor"], "azul")
            # users/{uid}/profile/main — the old /profile path
            # named a collection and saves always failed.
            self.assertIn(
                "/users/uid-9/profile/main",
                urlopen.call_args.args[0].full_url,
            )
        urlopen.side_effect = urllib.error.HTTPError(
            "https://firestore.googleapis.com/v1/x",
            404,
            "NOT_FOUND",
            {},
            BytesIO(b"{}"),
        )
        with tempfile.TemporaryDirectory() as directory:
            client = self._authed_client(directory)
            self.assertIsNone(client.get_profile("uid-9"))

    @patch("urllib.request.urlopen")
    def test_set_profile_patches_exactly_the_rule_fields(
        self, urlopen
    ):
        urlopen.return_value = FakeResponse(b"{}")
        with tempfile.TemporaryDirectory() as directory:
            client = self._authed_client(directory)
            client.set_profile(
                "uid-9", "Cao", "Olá!", "azul", "premium", "cao"
            )
            request = urlopen.call_args.args[0]
            self.assertEqual(request.get_method(), "PATCH")
            self.assertIn("/users/uid-9/profile/main", request.full_url)
            for field in (
                "displayName",
                "bio",
                "accentColor",
                "tier",
                "nick",
                "minecraftName",
                "listed",
            ):
                self.assertIn(
                    "updateMask.fieldPaths=" + field, request.full_url
                )
            body = json.loads(request.data.decode("utf-8"))
            self.assertEqual(
                set(body["fields"]),
                {
                    "displayName",
                    "bio",
                    "accentColor",
                    "tier",
                    "nick",
                    "minecraftName",
                    "listed",
                },
            )
            self.assertEqual(
                body["fields"]["minecraftName"], {"stringValue": ""}
            )
            self.assertEqual(
                body["fields"]["listed"], {"booleanValue": False}
            )
            self.assertEqual(
                body["fields"]["nick"], {"stringValue": "cao"}
            )
            self.assertEqual(
                body["fields"]["accentColor"], {"stringValue": "azul"}
            )
            self.assertEqual(
                body["fields"]["tier"], {"stringValue": "premium"}
            )

    @patch("urllib.request.urlopen")
    def test_nick_resolve_claim_and_delete(self, urlopen):
        # Resolve: nicks/{nick} -> owner UID; 404/403 -> None.
        urlopen.return_value = FakeResponse(
            json.dumps(
                {
                    "name": "projects/test-project/databases/(default)"
                    "/documents/nicks/maria",
                    "fields": {"uid": {"stringValue": "uid-9"}},
                }
            ).encode("utf-8")
        )
        with tempfile.TemporaryDirectory() as directory:
            client = self._authed_client(directory)
            self.assertEqual(client.resolve_nick("maria"), "uid-9")
            self.assertIn(
                "/documents/nicks/maria",
                urlopen.call_args.args[0].full_url,
            )
            self.assertIsNone(client.resolve_nick("Bad Nick!"))
        urlopen.side_effect = urllib.error.HTTPError(
            "https://firestore.googleapis.com/v1/x",
            404,
            "NOT_FOUND",
            {},
            BytesIO(b"{}"),
        )
        with tempfile.TemporaryDirectory() as directory:
            client = self._authed_client(directory)
            self.assertIsNone(client.resolve_nick("ninguem"))
        # Claim: create-only POST with documentId; a taken nick
        # (409/403 — create over an existing doc is an update the
        # rules refuse) returns False so the caller retries.
        urlopen.side_effect = None
        urlopen.return_value = FakeResponse(b"{}")
        with tempfile.TemporaryDirectory() as directory:
            client = self._authed_client(directory)
            self.assertTrue(client.claim_nick("maria"))
            request = urlopen.call_args.args[0]
            self.assertEqual(request.get_method(), "POST")
            self.assertIn(
                "/documents/nicks?documentId=maria", request.full_url
            )
            body = json.loads(request.data.decode("utf-8"))
            self.assertEqual(set(body["fields"]), {"uid", "createdAt"})
        urlopen.side_effect = urllib.error.HTTPError(
            "https://firestore.googleapis.com/v1/x",
            409,
            "ALREADY_EXISTS",
            {},
            BytesIO(b"{}"),
        )
        with tempfile.TemporaryDirectory() as directory:
            client = self._authed_client(directory)
            self.assertFalse(client.claim_nick("maria"))
        # Delete frees the nick; missing/refused returns False.
        urlopen.side_effect = None
        urlopen.return_value = FakeResponse(b"{}")
        with tempfile.TemporaryDirectory() as directory:
            client = self._authed_client(directory)
            self.assertTrue(client.delete_nick("maria"))
            request = urlopen.call_args.args[0]
            self.assertEqual(request.get_method(), "DELETE")
            self.assertIn("/documents/nicks/maria", request.full_url)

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
        client.local_id = ADMIN_UID
        return client

    @patch("urllib.request.urlopen")
    def test_list_reports_reads_rtdb_newest_first(self, urlopen):
        payload = {
            "-push-old": {
                "uid": "u2",
                "pageId": "terminal",
                "email": "b@example.com",
                "message": "Falta um exemplo.",
                "createdAt": "2026-12-10T09:00:00+00:00",
            },
            "-push-new": {
                "uid": "u1",
                "pageId": "instalar",
                "email": "a@example.com",
                "message": "Passo 2 falhou.",
                "createdAt": "2026-12-11T10:00:00+00:00",
            },
            "-push-bad": {"uid": "u1", "message": "curto"},
        }
        urlopen.return_value = FakeResponse(
            json.dumps(payload).encode("utf-8")
        )
        with tempfile.TemporaryDirectory() as directory:
            client = self._rtdb_client(directory)
            reports = client.list_reports()
            request = urlopen.call_args.args[0]
            self.assertEqual(request.get_method(), "GET")
            self.assertIn("/reports.json", request.full_url)
            self.assertIn("orderBy=%22createdAt%22", request.full_url)
            self.assertIn(
                "limitToLast=%d" % MAX_REPORTS, request.full_url
            )
            self.assertNotIn(":runQuery", request.full_url)
            self.assertEqual(len(reports), 2)
            self.assertEqual(reports[0]["uid"], "u1")
            self.assertEqual(reports[0]["pageId"], "instalar")
            self.assertEqual(reports[1]["uid"], "u2")

    @patch("urllib.request.urlopen")
    def test_list_reports_empty_result_is_an_empty_list(self, urlopen):
        urlopen.return_value = FakeResponse(b"null")
        with tempfile.TemporaryDirectory() as directory:
            client = self._rtdb_client(directory)
            self.assertEqual(client.list_reports(), [])


class PresenceDirectoryTests(unittest.TestCase):
    """Batch B: presence/{uid}, directory/{uid}, friends line."""

    NOW = 1_800_000_000_000

    def test_presence_record_is_the_exact_rules_shape(self):
        self.assertEqual(
            presence_record(True, self.NOW, "os"),
            {"online": True, "lastSeen": self.NOW, "where": "os"},
        )
        with self.assertRaises(ValueError):
            presence_record(True, self.NOW, "phone")

    def test_parse_presence_fresh_stale_and_legacy(self):
        fresh = parse_presence(
            {"online": True, "lastSeen": self.NOW - 30_000, "where": "app"},
            self.NOW,
        )
        self.assertTrue(fresh["online"])
        stale = parse_presence(
            {"online": True, "lastSeen": self.NOW - 600_000, "where": "app"},
            self.NOW,
        )
        self.assertFalse(stale["online"])
        legacy = parse_presence(
            {"lastSeen": "2026-12-14T16:00:00Z"}, self.NOW
        )
        self.assertFalse(legacy["online"])
        self.assertGreater(legacy["lastSeen"], 0)
        for bad in (
            None,
            {},
            {"online": True, "lastSeen": self.NOW, "where": "phone"},
            {"online": "yes", "lastSeen": self.NOW, "where": "os"},
            {"online": True, "lastSeen": -1, "where": "os"},
            {"online": True, "lastSeen": True, "where": "os"},
        ):
            self.assertIsNone(parse_presence(bad, self.NOW), bad)

    def test_format_presence_portuguese(self):
        self.assertEqual(format_presence(None, self.NOW), "")
        self.assertEqual(
            format_presence(
                {"online": True, "lastSeen": self.NOW}, self.NOW
            ),
            "online agora",
        )
        self.assertEqual(
            format_presence(
                {"online": False, "lastSeen": self.NOW - 30_000},
                self.NOW,
            ),
            "visto agora mesmo",
        )
        self.assertEqual(
            format_presence(
                {"online": False, "lastSeen": self.NOW - 7_200_000},
                self.NOW,
            ),
            "visto há 2 horas",
        )
        self.assertEqual(
            format_presence(
                {"online": False, "lastSeen": self.NOW - 86_400_000},
                self.NOW,
            ),
            "visto há 1 dia",
        )

    def test_directory_fields_are_the_exact_rules_shape(self):
        fields = directory_fields(
            "maria",
            "Maria",
            "premium",
            "Maria_MC",
            "2026-12-14T17:00:00Z",
        )
        self.assertEqual(
            set(fields),
            {"nick", "displayName", "tier", "minecraftName", "updatedAt"},
        )
        self.assertEqual(fields["nick"], {"stringValue": "maria"})
        self.assertEqual(
            fields["updatedAt"],
            {"timestampValue": "2026-12-14T17:00:00Z"},
        )
        # An invalid Minecraft name never reaches the directory.
        bad = directory_fields("maria", "Maria", "free", "not a name!")
        self.assertEqual(bad["minecraftName"], {"stringValue": ""})

    def test_friendship_line_shows_minecraft_and_presence(self):
        friendship = {
            "userA": "user-1",
            "userB": "user-2",
            "emailA": "one@example.com",
            "emailB": "two@example.com",
            "status": "accepted",
            "createdAt": "2026-12-14T10:00:00Z",
        }
        profile = {
            "displayName": "Maria",
            "nick": "maria",
            "tier": "free",
            "minecraftName": "Maria_MC",
        }
        line = format_friendship(
            friendship,
            "user-1",
            profile,
            False,
            {"online": True, "lastSeen": self.NOW, "where": "app"},
        )
        self.assertIn("Maria (@maria)", line)
        self.assertIn("Minecraft: Maria_MC", line)
        self.assertIn("online agora", line)


if __name__ == "__main__":
    unittest.main()
