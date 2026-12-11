import base64
import json
import tempfile
import unittest
import urllib.error
import zipfile
from pathlib import Path
from unittest.mock import patch

from caoatrevido_os.app_publisher import (
    AppPackage,
    AppPublisherError,
    load_app_package,
    publish_app_package,
)


class FakeResponse:
    def __init__(self, value):
        self.body = json.dumps(value).encode("utf-8")

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return None

    def read(self, _limit):
        return self.body


class AppPublisherTests(unittest.TestCase):
    def create_archive(self, path: Path, extra_files=None):
        manifest = {
            "id": "community_app",
            "name": "Community App",
            "version": "1.0.0",
            "entrypoint": "main.py",
            "files": ["main.py"],
            "dependencies": [],
        }
        with zipfile.ZipFile(path, "w") as archive:
            archive.writestr("apps/", "")
            archive.writestr("apps/community_app/", "")
            archive.writestr(
                "apps/community_app/manifest.json",
                json.dumps(manifest),
            )
            archive.writestr(
                "apps/community_app/main.py",
                "print('hello')\n",
            )
            for name, content in (extra_files or {}).items():
                archive.writestr(name, content)

    def test_reads_a_valid_store_layout_zip(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            archive_path = Path(temporary_directory) / "community.zip"
            self.create_archive(archive_path)

            package = load_app_package(archive_path)

        self.assertEqual(package.app_id, "community_app")
        self.assertEqual(package.version, "1.0.0")
        self.assertEqual(package.files["main.py"], b"print('hello')\n")

    def test_rejects_archive_path_traversal_and_undeclared_files(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            archive_path = Path(temporary_directory) / "unsafe.zip"
            self.create_archive(
                archive_path,
                {"apps/community_app/../outside.py": "print('bad')"},
            )

            with self.assertRaises(AppPublisherError):
                load_app_package(archive_path)

            archive_path = Path(temporary_directory) / "extra.zip"
            self.create_archive(
                archive_path,
                {"apps/community_app/extra.py": "print('extra')"},
            )
            with self.assertRaisesRegex(AppPublisherError, "corresponder exatamente"):
                load_app_package(archive_path)

    @patch("caoatrevido_os.app_publisher.urllib.request.urlopen")
    def test_publishes_directly_to_github_with_the_supplied_token(self, urlopen):
        manifest = json.dumps(
            {
                "id": "community_app",
                "name": "Community App",
                "version": "1.0.0",
                "entrypoint": "main.py",
                "files": ["main.py", "logo.bin"],
                "dependencies": [],
            }
        ).encode("utf-8")
        package = AppPackage(
            "community_app",
            "Community App",
            "1.0.0",
            manifest,
            {"main.py": b"print('hello')\n", "logo.bin": b"\x00\x01"},
        )
        responses = [
            {"object": {"sha": "a" * 40}},
            {"tree": {"sha": "b" * 40}},
            {
                "truncated": False,
                "tree": [
                    {
                        "path": "apps/community_app/old.py",
                        "type": "blob",
                        "sha": "c" * 40,
                    }
                ],
            },
            {"sha": "d" * 40},
            {"sha": "e" * 40},
            {"sha": "f" * 40},
            {"sha": "1" * 40},
            {"sha": "2" * 40},
            {},
        ]
        urlopen.side_effect = [FakeResponse(value) for value in responses]

        result = publish_app_package(package, "ghp_example_token")

        self.assertEqual(result["appId"], "community_app")
        self.assertEqual(result["commit"], "2" * 40)
        self.assertEqual(urlopen.call_count, 9)
        requests = [call.args[0] for call in urlopen.call_args_list]
        self.assertTrue(
            all(
                request.get_header("Authorization") == "Bearer ghp_example_token"
                for request in requests
            )
        )
        tree_payload = json.loads(requests[6].data.decode("utf-8"))
        self.assertTrue(
            any(
                entry["path"] == "apps/community_app/old.py"
                and entry["sha"] is None
                for entry in tree_payload["tree"]
            )
        )
        binary_blob_payload = json.loads(requests[3].data.decode("utf-8"))
        self.assertEqual(
            base64.b64decode(binary_blob_payload["content"]),
            package.files["logo.bin"],
        )
        blob_payload = json.loads(requests[5].data.decode("utf-8"))
        self.assertEqual(
            base64.b64decode(blob_payload["content"]),
            package.manifest,
        )

    @patch("caoatrevido_os.app_publisher.urllib.request.urlopen")
    def test_rejects_invalid_token_and_does_not_echo_token_in_http_errors(self, urlopen):
        with tempfile.TemporaryDirectory() as temporary_directory:
            archive_path = Path(temporary_directory) / "community.zip"
            self.create_archive(archive_path)
            package = load_app_package(archive_path)

        with self.assertRaises(AppPublisherError):
            publish_app_package(package, " ")
        urlopen.side_effect = urllib.error.HTTPError(
            "https://api.github.com/repos/example",
            401,
            "unauthorized",
            {},
            None,
        )
        with self.assertRaisesRegex(AppPublisherError, "GitHub recusou") as error:
            publish_app_package(package, "ghp_private_token")
        self.assertNotIn("ghp_private_token", str(error.exception))


if __name__ == "__main__":
    unittest.main()
