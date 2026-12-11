"""Installed apps: one owner-only record per (app, device).

The OS records an install under
users/{uid}/installedApps/{appId}_{deviceId} and removes the
record on uninstall, so the site can show "Já adicionada" with
the device names and still offer installing on the other
devices. A pending install may name one device (targetDeviceId);
without it, any device may pick the request up.
"""

from io import BytesIO
import json
import tempfile
import unittest
import urllib.error
from pathlib import Path
from unittest.mock import patch

from caoatrevido_os.admin import (
    installed_app_fields,
    installed_app_record_id,
    parse_installed_app_document,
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


def installed_app_document(record_id, **overrides):
    fields = {
        "appId": {"stringValue": "calculator"},
        "deviceId": {"stringValue": "device-1"},
        "deviceName": {"stringValue": "PC (Windows)"},
        "installedAt": {"timestampValue": "2026-12-11T10:00:00Z"},
    }
    fields.update(overrides)
    return {
        "name": "projects/test-project/databases/(default)/documents/users/user-1/installedApps/"
        + record_id,
        "fields": fields,
    }


class InstalledAppFieldsTests(unittest.TestCase):
    def test_record_id_joins_app_and_device(self):
        self.assertEqual(
            installed_app_record_id("calculator", "device-1"),
            "calculator_device-1",
        )

    def test_fields_are_only_the_four_validated_ones(self):
        fields = installed_app_fields(
            "calculator", "device-1", "PC (Windows)"
        )
        self.assertEqual(
            set(fields), {"appId", "deviceId", "deviceName", "installedAt"}
        )
        self.assertEqual(fields["appId"], {"stringValue": "calculator"})
        self.assertEqual(fields["deviceId"], {"stringValue": "device-1"})
        self.assertEqual(
            fields["deviceName"], {"stringValue": "PC (Windows)"}
        )
        self.assertIn("timestampValue", fields["installedAt"])
        # No secret is ever written to an installed-app record.
        self.assertNotIn("token", json.dumps(fields).lower())

    def test_fields_reject_bad_shapes(self):
        with self.assertRaises(ValueError):
            installed_app_fields("notanapp", "device-1", "PC")
        with self.assertRaises(ValueError):
            installed_app_fields("calculator", "bad device!", "PC")
        with self.assertRaises(ValueError):
            installed_app_fields("calculator", "device-1", "x" * 101)

    def test_parse_full_document(self):
        parsed = parse_installed_app_document(
            installed_app_document("calculator_device-1")
        )
        self.assertEqual(parsed["recordId"], "calculator_device-1")
        self.assertEqual(parsed["appId"], "calculator")
        self.assertEqual(parsed["deviceId"], "device-1")
        self.assertEqual(parsed["deviceName"], "PC (Windows)")
        self.assertEqual(parsed["installedAt"], "2026-12-11T10:00:00Z")

    def test_parse_rejects_wrong_shapes(self):
        self.assertIsNone(parse_installed_app_document(None))
        self.assertIsNone(parse_installed_app_document({}))
        # Record id must be appId + "_" + deviceId.
        self.assertIsNone(
            parse_installed_app_document(
                installed_app_document("calculator_device-2")
            )
        )
        self.assertIsNone(
            parse_installed_app_document(
                installed_app_document(
                    "calculator_device-1",
                    appId={"stringValue": "notanapp"},
                )
            )
        )
        self.assertIsNone(
            parse_installed_app_document(
                installed_app_document(
                    "calculator_device-1",
                    deviceName={"stringValue": "x" * 101},
                )
            )
        )
        self.assertIsNone(
            parse_installed_app_document(
                installed_app_document(
                    "calculator_device-1",
                    installedAt={"stringValue": "not a timestamp"},
                )
            )
        )
        self.assertIsNone(
            parse_installed_app_document(
                installed_app_document(
                    "calculator_device-1",
                    extra={"stringValue": "x"},
                )
            )
        )


class InstalledAppClientTests(unittest.TestCase):
    def make_client(self, directory):
        config_path = Path(directory) / "firebase_config.json"
        config_path.write_text(
            json.dumps({"apiKey": "public-key", "projectId": "test-project"}),
            encoding="utf-8",
        )
        return FirebaseClient(config_path)

    def _installed_client(self, directory):
        client = self.make_client(directory)
        client.id_token = "test-token"
        client.local_id = "user-1"
        return client

    @patch("urllib.request.urlopen")
    def test_record_installed_app_patches_the_record(self, urlopen):
        with tempfile.TemporaryDirectory() as directory:
            client = self._installed_client(directory)
            urlopen.return_value = FakeResponse(b"{}")
            record_id = client.record_installed_app(
                "user-1", "calculator", "device-1", "PC (Windows)"
            )
            self.assertEqual(record_id, "calculator_device-1")
            request = urlopen.call_args.args[0]
            self.assertEqual(request.method, "PATCH")
            self.assertTrue(
                request.full_url.endswith(
                    "/users/user-1/installedApps/calculator_device-1"
                )
            )
            payload = json.loads(request.data.decode("utf-8"))
            self.assertEqual(
                set(payload["fields"]),
                {"appId", "deviceId", "deviceName", "installedAt"},
            )
            self.assertEqual(
                payload["fields"]["deviceName"],
                {"stringValue": "PC (Windows)"},
            )

    @patch("urllib.request.urlopen")
    def test_record_installed_app_needs_sign_in(self, urlopen):
        with tempfile.TemporaryDirectory() as directory:
            client = self.make_client(directory)
            with self.assertRaises(FirebaseError):
                client.record_installed_app(
                    "user-1", "calculator", "device-1", "PC"
                )
            urlopen.assert_not_called()

    @patch("urllib.request.urlopen")
    def test_remove_installed_app_returns_false_on_404(self, urlopen):
        with tempfile.TemporaryDirectory() as directory:
            client = self._installed_client(directory)
            urlopen.return_value = FakeResponse(b"{}")
            self.assertTrue(
                client.remove_installed_app("user-1", "calculator", "device-1")
            )
            request = urlopen.call_args.args[0]
            self.assertEqual(request.method, "DELETE")
            self.assertTrue(
                request.full_url.endswith(
                    "/users/user-1/installedApps/calculator_device-1"
                )
            )
            urlopen.side_effect = http_404()
            self.assertFalse(
                client.remove_installed_app("user-1", "calculator", "device-1")
            )

    @patch("urllib.request.urlopen")
    def test_list_installed_apps_parses_documents(self, urlopen):
        with tempfile.TemporaryDirectory() as directory:
            client = self._installed_client(directory)
            urlopen.return_value = FakeResponse(
                json.dumps(
                    {
                        "documents": [
                            installed_app_document("calculator_device-1"),
                            installed_app_document(
                                "pomodoro_device-1",
                                appId={"stringValue": "pomodoro"},
                                deviceName={"stringValue": "PC (Windows)"},
                            ),
                            {"name": "x", "fields": {"appId": {"stringValue": "bogus"}}},
                        ]
                    }
                ).encode("utf-8")
            )
            records = client.list_installed_apps("user-1")
            self.assertEqual(
                [record["appId"] for record in records],
                ["calculator", "pomodoro"],
            )
            self.assertEqual(records[0]["deviceId"], "device-1")

    @patch("urllib.request.urlopen")
    def test_list_pending_installs_reads_target_device(self, urlopen):
        with tempfile.TemporaryDirectory() as directory:
            client = self._installed_client(directory)
            urlopen.return_value = FakeResponse(
                json.dumps(
                    {
                        "documents": [
                            {
                                "name": "projects/test-project/databases/(default)/documents/users/user-1/pendingInstalls/calculator",
                                "fields": {
                                    "appId": {"stringValue": "calculator"},
                                    "status": {"stringValue": "pending"},
                                    "error": {"stringValue": ""},
                                    "targetDeviceId": {"stringValue": "device-2"},
                                },
                            },
                            {
                                "name": "projects/test-project/databases/(default)/documents/users/user-1/pendingInstalls/pomodoro",
                                "fields": {
                                    "appId": {"stringValue": "pomodoro"},
                                    "status": {"stringValue": "pending"},
                                    "error": {"stringValue": ""},
                                },
                            },
                        ]
                    }
                ).encode("utf-8")
            )
            requests = client.list_pending_installs("user-1")
            self.assertEqual(
                requests[0]["targetDeviceId"], "device-2"
            )
            # Missing targetDeviceId means any device, as before.
            self.assertEqual(requests[1]["targetDeviceId"], "")


class AppstoreUninstallCommandTests(unittest.TestCase):
    def setUp(self):
        self.engine = CommandEngine(
            is_admin=lambda: False,
            language_fn=lambda key, **values: translate(key, "pt", **values),
        )

    def test_appstore_uninstall_returns_the_action(self):
        result = self.engine.execute("appstore uninstall calculator")
        self.assertEqual(result.action, "appstore:uninstall:calculator")

    def test_appstore_uninstall_rejects_bad_ids(self):
        # A well-formed but unpublished id parses (install behaves
        # the same way); only a malformed id shows the usage.
        result = self.engine.execute("appstore uninstall notanapp")
        self.assertEqual(result.action, "appstore:uninstall:notanapp")
        result = self.engine.execute("appstore uninstall bad id!")
        self.assertIsNone(result.action)
        self.assertIn("Uso: appstore", result.output)
        result = self.engine.execute("appstore uninstall")
        self.assertIsNone(result.action)
        self.assertIn("Uso: appstore", result.output)

    def test_appstore_help_lists_uninstall(self):
        result = self.engine.execute("help")
        self.assertIn("uninstall", result.output)


if __name__ == "__main__":
    unittest.main()
