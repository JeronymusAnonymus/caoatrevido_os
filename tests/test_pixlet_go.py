import hashlib
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from caoatrevido_os.pixlet_go import (
    MANAGED_FILES,
    PixletGoError,
    PixletGoUpdater,
    PixletGoUpdate,
)
from caoatrevido_os.updater import git_blob_sha


class PixletGoUpdaterTests(unittest.TestCase):
    def test_check_reports_a_new_main_commit(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            updater = PixletGoUpdater(Path(temporary_directory))
            commit = "a" * 40

            with patch.object(updater, "_fetch_json", return_value={"sha": commit}):
                result = updater.check()

            self.assertEqual(result, PixletGoUpdate(commit, True))

    def test_install_verifies_files_and_preserves_browser_data(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            updater = PixletGoUpdater(root)
            commit = "b" * 40
            contents = {
                path: ("verified " + path + "\n").encode("utf-8")
                for path in MANAGED_FILES
            }
            tree = {
                "truncated": False,
                "tree": [
                    {
                        "path": path,
                        "mode": "100644",
                        "type": "blob",
                        "sha": git_blob_sha(content),
                    }
                    for path, content in contents.items()
                ],
            }
            app_data = updater.source_dir / "local_data"
            app_data.mkdir(parents=True)
            (app_data / "settings.json").write_text(
                '{"keep":true}', encoding="utf-8"
            )

            with patch.object(updater, "_fetch_json", return_value=tree), patch.object(
                updater,
                "_fetch_bytes",
                side_effect=lambda url: contents[url.rsplit("/", 1)[1]],
            ), patch.object(updater, "_prepare_environment") as prepare:
                updated_count = updater.install(PixletGoUpdate(commit, True))

            self.assertEqual(updated_count, len(MANAGED_FILES))
            self.assertEqual(
                (updater.source_dir / "qt_browser.py").read_bytes(),
                contents["qt_browser.py"],
            )
            self.assertEqual(
                (app_data / "settings.json").read_text(encoding="utf-8"),
                '{"keep":true}',
            )
            metadata = updater._read_metadata()
            self.assertEqual(metadata["commit"], commit)
            self.assertEqual(
                metadata["requirements_sha256"],
                hashlib.sha256(contents["requirements.txt"]).hexdigest(),
            )
            prepare.assert_called_once()

    def test_install_rejects_a_file_with_an_unverified_git_hash(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            updater = PixletGoUpdater(Path(temporary_directory))
            commit = "c" * 40
            tree = {
                "truncated": False,
                "tree": [
                    {
                        "path": path,
                        "mode": "100644",
                        "type": "blob",
                        "sha": "d" * 40,
                    }
                    for path in MANAGED_FILES
                ],
            }

            with patch.object(updater, "_fetch_json", return_value=tree), patch.object(
                updater, "_fetch_bytes", return_value=b"not the expected file"
            ), self.assertRaises(PixletGoError):
                updater.install(PixletGoUpdate(commit, True))

            self.assertFalse(updater.source_dir.exists())
            self.assertFalse(updater.metadata_path.exists())

    def test_launch_uses_the_dedicated_environment_and_browser_source(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            updater = PixletGoUpdater(Path(temporary_directory))
            commit = "e" * 40
            updater.source_dir.mkdir(parents=True)
            (updater.source_dir / "qt_browser.py").write_text(
                "print('browser')", encoding="utf-8"
            )
            updater.python_executable.parent.mkdir(parents=True)
            updater.python_executable.write_bytes(b"python")
            updater._write_metadata(commit, "f" * 64)

            with patch("caoatrevido_os.pixlet_go.subprocess.Popen") as popen:
                updater.launch()

            arguments, options = popen.call_args
            self.assertEqual(arguments[0][0], str(updater.python_executable))
            self.assertEqual(arguments[0][1], str(updater.source_dir / "qt_browser.py"))
            self.assertEqual(options["cwd"], str(updater.source_dir))
            self.assertNotIn("shell", options)


if __name__ == "__main__":
    unittest.main()
