import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock
from unittest.mock import patch

from caoatrevido_os.app_store import (
    APP_STORE_API,
    APP_STORE_RAW,
    AppStoreError,
    AppStoreManager,
    is_valid_app_id,
)
from caoatrevido_os.updater import git_blob_sha


class AppStoreManagerTests(unittest.TestCase):
    def test_rejects_windows_reserved_ids_and_package_paths(self):
        self.assertFalse(is_valid_app_id("con"))
        self.assertFalse(is_valid_app_id("lpt1"))
        with self.assertRaises(AppStoreError):
            AppStoreManager._safe_relative_path("assets/NUL.txt")

    def test_terminate_running_apps_escalates_to_kill_after_timeout(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            manager = AppStoreManager(Path(temporary_directory))
            process = Mock()
            process.poll.side_effect = [None, 0]
            process.wait.side_effect = [
                subprocess.TimeoutExpired(["app"], timeout=3),
                0,
            ]
            manager._running_processes.append(process)

            count = manager.terminate_running_apps()

            self.assertEqual(count, 1)
            process.terminate.assert_called_once_with()
            process.kill.assert_called_once_with()
            self.assertEqual(manager._running_processes, [])

    def test_published_catalog_discovers_a_new_manifest_id(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            manager = AppStoreManager(Path(temporary_directory))
            commit = "a" * 40
            app_id = "community_app"
            manifest = json.dumps(
                {
                    "id": app_id,
                    "name": "Community App",
                    "description": "A published community app.",
                    "version": "1.0.0",
                    "entrypoint": "main.py",
                    "files": ["main.py"],
                    "dependencies": [],
                }
            ).encode("utf-8")
            tree = [
                {
                    "path": "apps/" + app_id + "/manifest.json",
                    "mode": "100644",
                    "type": "blob",
                    "sha": git_blob_sha(manifest),
                    "size": len(manifest),
                },
                {
                    "path": "runtime/caos_app_runtime.py",
                    "mode": "100644",
                    "type": "blob",
                    "sha": git_blob_sha(b"pass\n"),
                    "size": len(b"pass\n"),
                },
            ]

            with patch.object(
                manager,
                "_fetch_json",
                side_effect=[
                    {"sha": commit},
                    {"truncated": False, "tree": tree},
                ],
            ), patch.object(
                AppStoreManager,
                "_fetch_bytes",
                side_effect=[manifest],
            ):
                published = manager.published_catalog()

            self.assertEqual(published[app_id].name, "Community App")
            self.assertEqual(published[app_id].description, "A published community app.")

    def test_install_verifies_package_files_and_launches_with_its_venv(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            manager = AppStoreManager(Path(temporary_directory))
            commit = "b" * 40
            app_id = "community_app"
            files = {
                "main.py": b"print('calculator')\n",
                "manifest.json": json.dumps(
                    {
                        "id": app_id,
                        "version": "1.2.0",
                        "entrypoint": "main.py",
                        "files": ["main.py"],
                        "dependencies": ["example-package>=1.2"],
                    }
                ).encode("utf-8"),
                "runtime/caos_app_runtime.py": b"def run_app(app_id): pass\n",
            }
            tree = [
                {
                    "path": (
                        "runtime/caos_app_runtime.py"
                        if path == "runtime/caos_app_runtime.py"
                        else "apps/" + app_id + "/" + path
                    ),
                    "mode": "100644",
                    "type": "blob",
                    "sha": git_blob_sha(content),
                    "size": len(content),
                }
                for path, content in files.items()
            ]

            def fetch_json(url):
                if url == APP_STORE_API + "/commits/main":
                    return {"sha": commit}
                if url == APP_STORE_API + "/git/trees/" + commit + "?recursive=1":
                    return {"truncated": False, "tree": tree}
                self.fail("Unexpected metadata URL: " + url)

            def fetch_bytes(url, _limit):
                repository_path = url.removeprefix(APP_STORE_RAW + "/" + commit + "/")
                if repository_path == "runtime/caos_app_runtime.py":
                    return files[repository_path]
                return files[repository_path.removeprefix("apps/" + app_id + "/")]

            def create_fake_environment(environment_root, dependencies, _output):
                self.assertEqual(dependencies, ["example-package>=1.2"])
                executable = (
                    environment_root / "Scripts" / "python.exe"
                    if os.name == "nt"
                    else environment_root / "bin" / "python"
                )
                executable.parent.mkdir(parents=True)
                executable.write_text("test python", encoding="utf-8")

            with patch.object(manager, "_fetch_json", side_effect=fetch_json), patch.object(
                AppStoreManager, "_fetch_bytes", side_effect=fetch_bytes
            ), patch.object(
                AppStoreManager,
                "_prepare_environment",
                side_effect=create_fake_environment,
            ):
                installed = manager.install(app_id)

            self.assertEqual(installed.version, "1.2.0")
            source = (
                Path(temporary_directory)
                / app_id
                / commit
                / "source"
                / "main.py"
            )
            self.assertEqual(source.read_bytes(), files["main.py"])
            self.assertEqual(
                source.parent.joinpath("caos_app_runtime.py").read_bytes(),
                files["runtime/caos_app_runtime.py"],
            )
            self.assertEqual(manager.installed_apps()[app_id], installed)

            with patch("caoatrevido_os.app_store.subprocess.Popen") as popen:
                manager.launch(app_id)

            launch_args = popen.call_args.args[0]
            self.assertEqual(launch_args[-1], str(source))
            self.assertFalse(popen.call_args.kwargs["shell"])

    def test_install_rejects_path_traversal_and_unsafe_dependencies(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            manager = AppStoreManager(Path(temporary_directory))
            commit = "c" * 40
            manifest = json.dumps(
                {
                    "id": "calculator",
                    "version": "1.0",
                    "entrypoint": "../outside.py",
                    "files": ["main.py"],
                }
            ).encode("utf-8")
            tree = [
                {
                    "path": "apps/calculator/manifest.json",
                    "mode": "100644",
                    "type": "blob",
                    "sha": git_blob_sha(manifest),
                    "size": len(manifest),
                }
            ]

            with patch.object(
                manager,
                "_fetch_json",
                side_effect=[
                    {"sha": commit},
                    {"truncated": False, "tree": tree},
                ],
            ), patch.object(
                AppStoreManager,
                "_fetch_bytes",
                return_value=manifest,
            ):
                with self.assertRaises(AppStoreError):
                    manager.install("calculator")

            with self.assertRaises(AppStoreError):
                AppStoreManager._requirements_for_manifest(
                    {"dependencies": ["https://example.com/evil.whl"]}
                )

    def test_install_rejects_a_package_file_with_a_mismatched_git_hash(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            manager = AppStoreManager(Path(temporary_directory))
            commit = "d" * 40
            manifest = json.dumps(
                {
                    "id": "calculator",
                    "version": "1.0",
                    "entrypoint": "main.py",
                    "files": ["main.py"],
                }
            ).encode("utf-8")
            tree = [
                {
                    "path": "apps/calculator/manifest.json",
                    "mode": "100644",
                    "type": "blob",
                    "sha": git_blob_sha(manifest),
                    "size": len(manifest),
                },
                {
                    "path": "apps/calculator/main.py",
                    "mode": "100644",
                    "type": "blob",
                    "sha": "e" * 40,
                    "size": len(b"print('actual')\n"),
                },
                {
                    "path": "runtime/caos_app_runtime.py",
                    "mode": "100644",
                    "type": "blob",
                    "sha": git_blob_sha(b"pass\n"),
                    "size": len(b"pass\n"),
                },
            ]

            def fetch_bytes(url, _limit):
                if url.endswith("/apps/calculator/manifest.json"):
                    return manifest
                if url.endswith("/apps/calculator/main.py"):
                    return b"print('actual')\n"
                return b"pass\n"

            with patch.object(
                manager,
                "_fetch_json",
                side_effect=[
                    {"sha": commit},
                    {"truncated": False, "tree": tree},
                ],
            ), patch.object(
                AppStoreManager, "_fetch_bytes", side_effect=fetch_bytes
            ):
                with self.assertRaisesRegex(AppStoreError, "hash Git falhou"):
                    manager.install("calculator")

    def _craft_installed_app(self, root, app_id="calculator"):
        """A complete installed app, as install() would leave it."""
        commit = "c" * 40
        python_path = (
            Path(root) / app_id / commit / "venv" / "Scripts" / "python.exe"
            if os.name == "nt"
            else Path(root) / app_id / commit / "venv" / "bin" / "python"
        )
        python_path.parent.mkdir(parents=True)
        python_path.write_text("test python", encoding="utf-8")
        source = Path(root) / app_id / commit / "source" / "main.py"
        source.parent.mkdir(parents=True)
        source.write_text("print('calculator')\n", encoding="utf-8")
        metadata_path = Path(root) / "installed.json"
        metadata_path.write_text(
            json.dumps(
                {
                    app_id: {
                        "name": "Calculadora",
                        "version": "1.0",
                        "commit": commit,
                        "entrypoint": "main.py",
                    }
                },
                ensure_ascii=False,
            ),
            encoding="utf-8",
        )
        return commit

    def test_uninstall_removes_the_folder_and_metadata(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            manager = AppStoreManager(Path(temporary_directory))
            self._craft_installed_app(temporary_directory)
            self.assertIn("calculator", manager.installed_apps())

            removed = manager.uninstall("calculator")

            self.assertEqual(removed.name, "Calculadora")
            self.assertEqual(removed.version, "1.0")
            self.assertNotIn("calculator", manager.installed_apps())
            self.assertFalse(
                (Path(temporary_directory) / "calculator").exists()
            )
            self.assertEqual(
                json.loads(
                    (Path(temporary_directory) / "installed.json").read_text(
                        encoding="utf-8"
                    )
                ),
                {},
            )

    def test_uninstall_refuses_an_app_that_is_not_installed(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            manager = AppStoreManager(Path(temporary_directory))
            with self.assertRaisesRegex(
                AppStoreError, "ainda não está instalada"
            ):
                manager.uninstall("calculator")
            with self.assertRaises(AppStoreError):
                manager.uninstall("notanapp")

    def test_uninstall_clears_a_half_broken_install(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            manager = AppStoreManager(Path(temporary_directory))
            # Metadata without the files: installed_apps() sees
            # nothing, but uninstall still clears the leftovers.
            (Path(temporary_directory) / "installed.json").write_text(
                json.dumps(
                    {
                        "calculator": {
                            "name": "Calculadora",
                            "version": "1.0",
                            "commit": "c" * 40,
                            "entrypoint": "main.py",
                        }
                    }
                ),
                encoding="utf-8",
            )
            self.assertNotIn("calculator", manager.installed_apps())
            removed = manager.uninstall("calculator")
            self.assertEqual(removed.name, "Calculadora")
            self.assertEqual(
                json.loads(
                    (Path(temporary_directory) / "installed.json").read_text(
                        encoding="utf-8"
                    )
                ),
                {},
            )

if __name__ == "__main__":
    unittest.main()
