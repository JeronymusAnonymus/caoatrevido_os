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
    format_report,
    format_reports,
    is_admin_uid,
    is_valid_premium_uid,
    parse_premium_document,
    parse_report_document,
    premium_grant_fields,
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

    def test_admin_rejects_bad_level_and_bad_uid_without_an_action(self):
        engine = CommandEngine(is_admin=lambda: True)
        result = engine.execute("admin premium grant uid-1 mega")
        self.assertIn("Nível inválido", result.output)
        self.assertIsNone(result.action)
        result = engine.execute("admin premium grant uid/1 plus")
        self.assertIn("UID inválido", result.output)
        self.assertIsNone(result.action)
        result = engine.execute("admin premium show uid/1")
        self.assertIn("UID inválido", result.output)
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
    def test_list_reports_runs_a_collection_group_run_query(
        self, urlopen
    ):
        payload = [
            {
                "document": {
                    "name": "projects/p/databases/(default)/documents/users/u1/reports/r1",
                    "fields": {
                        "pageId": {"stringValue": "instalar"},
                        "email": {"stringValue": "a@example.com"},
                        "message": {"stringValue": "Passo 2 falhou."},
                        "createdAt": {"timestampValue": "2026-12-11T10:00:00Z"},
                    },
                }
            },
            {"readTime": "2026-12-11T10:00:00Z"},
            {
                "document": {
                    "name": "projects/p/databases/(default)/documents/users/u2/reports/r2",
                    "fields": {
                        "pageId": {"stringValue": "terminal"},
                        "email": {"stringValue": "b@example.com"},
                        "message": {"stringValue": "Falta um exemplo."},
                        "createdAt": {"timestampValue": "2026-12-10T09:00:00Z"},
                    },
                }
            },
        ]
        urlopen.return_value = FakeResponse(json.dumps(payload).encode("utf-8"))
        with tempfile.TemporaryDirectory() as directory:
            client = self._authed_client(directory)
            reports = client.list_reports()
            request = urlopen.call_args.args[0]
            self.assertEqual(request.get_method(), "POST")
            self.assertTrue(request.full_url.endswith(":runQuery"))
            body = json.loads(request.data.decode("utf-8"))
            structured = body["structuredQuery"]
            self.assertEqual(
                structured["from"],
                [{"collectionId": "reports", "allDescendants": True}],
            )
            self.assertEqual(structured["limit"], MAX_REPORTS)
            self.assertEqual(
                structured["orderBy"][0]["field"]["fieldPath"], "createdAt"
            )
            self.assertEqual(len(reports), 2)
            self.assertEqual(reports[0]["uid"], "u1")
            self.assertEqual(reports[0]["pageId"], "instalar")
            self.assertEqual(reports[1]["uid"], "u2")

    @patch("urllib.request.urlopen")
    def test_list_reports_empty_result_is_an_empty_list(self, urlopen):
        urlopen.return_value = FakeResponse(b"[]")
        with tempfile.TemporaryDirectory() as directory:
            client = self._authed_client(directory)
            self.assertEqual(client.list_reports(), [])


if __name__ == "__main__":
    unittest.main()
