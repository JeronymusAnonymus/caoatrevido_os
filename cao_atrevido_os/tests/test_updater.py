import io
import subprocess
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

from caoatrevido_os.updater import (
    GitHubUpdater,
    UpdateError,
    UpdateInfo,
    git_blob_sha,
)


class GitHubUpdaterTests(unittest.TestCase):
    def test_update_replaces_application_files_and_preserves_local_data(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            (root / "caoatrevido_os").mkdir()
            (root / "icons").mkdir()
            (root / "main.py").write_text("old main\n", encoding="utf-8")
            (root / "caoatrevido_os" / "__init__.py").write_text(
                "old package\n", encoding="utf-8"
            )
            (root / "icons" / "File explorer ca_os icon.png").write_bytes(
                b"old icon"
            )
            (root / "firebase_config.json").write_text(
                '{"local": true}', encoding="utf-8"
            )
            (root / "local-notes.txt").write_text(
                "local notes", encoding="utf-8"
            )
            (root / "data").mkdir()
            (root / "data" / "caoatrevido.db").write_bytes(b"local database")

            # GitHub tree / zipball paths are repo-relative: every OS
            # file carries the cao_atrevido_os/ prefix. The updater
            # strips it and manages paths relative to the OS folder.
            contents = {
                "main.py": b"new main\n",
                "caoatrevido_os/__init__.py": b"new package\n",
                "icons/File explorer ca_os icon.png": b"new icon",
                "assets/fonts/mojangles-v2.otf": b"new font",
                "requirements.txt": b"Pillow>=11.3\n",
            }
            commit = "a" * 40
            files = {
                path: git_blob_sha(content)
                for path, content in contents.items()
            }
            tree = [
                {
                    # The site is not an OS file: it must be ignored
                    # by the updater even though it is in the tree.
                    "path": "site/index.html",
                    "mode": "100644",
                    "type": "blob",
                    "sha": git_blob_sha(b"<html>site</html>\n"),
                }
            ] + [
                {
                    "path": "cao_atrevido_os/" + path,
                    "mode": "100644",
                    "type": "blob",
                    "sha": sha,
                }
                for path, sha in files.items()
            ]
            archive_bytes = io.BytesIO()
            with zipfile.ZipFile(archive_bytes, "w") as archive:
                for path, content in contents.items():
                    archive.writestr(
                        "owner-caoatrevido_os-" + commit[:7]
                        + "/cao_atrevido_os/" + path,
                        content,
                    )

            updater = GitHubUpdater(root)
            with patch.object(
                updater,
                "_fetch_json",
                side_effect=[{"sha": commit}, {"truncated": False, "tree": tree}],
            ), patch.object(
                updater, "_fetch_bytes", return_value=archive_bytes.getvalue()
            ):
                update = updater.check()
                updated_count = updater.install(update)

            self.assertEqual(updated_count, 5)
            self.assertEqual((root / "main.py").read_bytes(), contents["main.py"])
            self.assertEqual(
                (root / "caoatrevido_os" / "__init__.py").read_bytes(),
                contents["caoatrevido_os/__init__.py"],
            )
            self.assertEqual(
                (root / "icons" / "File explorer ca_os icon.png").read_bytes(),
                contents["icons/File explorer ca_os icon.png"],
            )
            self.assertEqual(
                (root / "requirements.txt").read_bytes(),
                contents["requirements.txt"],
            )
            self.assertEqual(
                (root / "assets" / "fonts" / "mojangles-v2.otf").read_bytes(),
                contents["assets/fonts/mojangles-v2.otf"],
            )
            self.assertEqual(
                (root / "firebase_config.json").read_text(encoding="utf-8"),
                '{"local": true}',
            )
            self.assertEqual(
                (root / "local-notes.txt").read_text(encoding="utf-8"),
                "local notes",
            )
            self.assertEqual(
                (root / "data" / "caoatrevido.db").read_bytes(),
                b"local database",
            )

    def test_zipball_update_never_writes_site_files(self):
        # The zipball carries the whole repo (including site/), but
        # only files under cao_atrevido_os/ may ever reach the disk.
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            (root / "caoatrevido_os").mkdir()
            (root / "main.py").write_text("old main\n", encoding="utf-8")
            commit = "c" * 40
            contents = {"main.py": b"new main\n"}
            tree = [
                {
                    "path": "site/index.html",
                    "mode": "100644",
                    "type": "blob",
                    "sha": git_blob_sha(b"<html>site</html>\n"),
                },
                {
                    "path": "cao_atrevido_os/main.py",
                    "mode": "100644",
                    "type": "blob",
                    "sha": git_blob_sha(contents["main.py"]),
                },
            ]
            archive_bytes = io.BytesIO()
            with zipfile.ZipFile(archive_bytes, "w") as archive:
                archive.writestr(
                    "owner-caoatrevido_os-" + commit[:7] + "/site/index.html",
                    b"<html>site</html>\n",
                )
                archive.writestr(
                    "owner-caoatrevido_os-" + commit[:7] + "/site/wiki.json",
                    b'{"pages": []}\n',
                )
                archive.writestr(
                    "owner-caoatrevido_os-"
                    + commit[:7]
                    + "/cao_atrevido_os/main.py",
                    contents["main.py"],
                )

            updater = GitHubUpdater(root)
            with patch.object(
                updater,
                "_fetch_json",
                side_effect=[{"sha": commit}, {"truncated": False, "tree": tree}],
            ), patch.object(
                updater, "_fetch_bytes", return_value=archive_bytes.getvalue()
            ):
                update = updater.check()
                updated_count = updater.install(update)

            self.assertEqual(updated_count, 1)
            self.assertEqual((root / "main.py").read_bytes(), b"new main\n")
            self.assertFalse((root / "site").exists())

    def test_check_reports_no_update_when_local_files_match_github(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            content = b"same\n"
            (root / "main.py").write_bytes(content)
            commit = "b" * 40
            tree = [
                {
                    "path": "cao_atrevido_os/main.py",
                    "mode": "100644",
                    "type": "blob",
                    "sha": git_blob_sha(content),
                }
            ]
            updater = GitHubUpdater(root)

            with patch.object(
                updater,
                "_fetch_json",
                side_effect=[{"sha": commit}, {"truncated": False, "tree": tree}],
            ):
                update = updater.check()

            self.assertFalse(update.available)
            self.assertEqual(update.commit, commit)

    def test_check_strips_os_folder_prefix_and_ignores_site_files(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            content = b"same\n"
            (root / "main.py").write_bytes(content)
            commit = "b" * 40
            tree = [
                {
                    "path": "cao_atrevido_os/main.py",
                    "mode": "100644",
                    "type": "blob",
                    "sha": git_blob_sha(content),
                },
                {
                    "path": "site/index.html",
                    "mode": "100644",
                    "type": "blob",
                    "sha": git_blob_sha(b"<html>site</html>\n"),
                },
                {
                    "path": "netlify.toml",
                    "mode": "100644",
                    "type": "blob",
                    "sha": git_blob_sha(b"publish\n"),
                },
            ]
            updater = GitHubUpdater(root)

            with patch.object(
                updater,
                "_fetch_json",
                side_effect=[{"sha": commit}, {"truncated": False, "tree": tree}],
            ):
                update = updater.check()

            # Only the OS file is managed, keyed by its path relative
            # to the OS folder; site and repo-root files are ignored.
            self.assertFalse(update.available)
            self.assertEqual(list(update.files), ["main.py"])

    def test_git_checkout_is_detected_in_parent_directory(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            repo_root = Path(temporary_directory)
            os_folder = repo_root / "cao_atrevido_os"
            os_folder.mkdir()
            (repo_root / ".git").mkdir()
            updater = GitHubUpdater(os_folder)
            self.assertTrue(updater._has_git_checkout())

    def test_git_checkout_with_local_changes_is_never_overwritten(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            (root / ".git").mkdir()
            local_main = root / "main.py"
            local_main.write_text("uncommitted local work\n", encoding="utf-8")
            updater = GitHubUpdater(root)
            info = UpdateInfo("a" * 40, {"main.py": "b" * 40}, ["main.py"])
            status = subprocess.CompletedProcess(
                args=["git", "status"], returncode=0, stdout=" M main.py\n", stderr=""
            )
            with patch.object(updater, "_run_git", return_value=status):
                with self.assertRaises(UpdateError):
                    updater.install(info)

            self.assertEqual(
                local_main.read_text(encoding="utf-8"), "uncommitted local work\n"
            )
