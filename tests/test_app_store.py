import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from caoatrevido_os.app_store import (
    APP_STORE_API,
    APP_STORE_RAW,
    STORE_CATALOG,
    AppStoreError,
    AppStoreManager,
)
from caoatrevido_os.updater import git_blob_sha


class AppStoreManagerTests(unittest.TestCase):
    def test_published_apps_are_limited_to_the_local_catalog(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            manager = AppStoreManager(Path(temporary_directory))
            commit = "a" * 40
            tree = [
                {
                    "path": "apps/" + STORE_CATALOG[0].app_id + "/manifest.json",
                    "type": "blob",
                },
                {"path": "apps/unlisted/manifest.json", "type": "blob"},
                {"path": "runtime/caos_app_runtime.py", "type": "blob"},
            ]

            with patch.object(
                manager,
                "_fetch_json",
                side_effect=[
                    {"sha": commit},
                    {"truncated": False, "tree": tree},
                ],
            ) as fetch_json:
                published = manager.published_apps()

            self.assertEqual(published, {STORE_CATALOG[0].app_id})
            self.assertEqual(
                fetch_json.call_args_list[0].args[0],
                APP_STORE_API + "/commits/main",
            )

    def test_install_verifies_package_files_and_launches_with_its_venv(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            manager = AppStoreManager(Path(temporary_directory))
            commit = "b" * 40
            app_id = "calculator"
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

    def test_seed_directory_has_transferable_package_for_each_store_app(self):
        project_root = Path(__file__).resolve().parents[1]
        seed_apps = project_root / "appstore-seed" / "apps"
        manifests = {
            path.parent.name: json.loads(path.read_text(encoding="utf-8"))
            for path in seed_apps.glob("*/manifest.json")
        }

        self.assertEqual(set(manifests), {app.app_id for app in STORE_CATALOG})
        for app_id, manifest in manifests.items():
            self.assertEqual(manifest["id"], app_id)
            self.assertEqual(manifest["entrypoint"], "main.py")
            self.assertIn("main.py", manifest["files"])
            self.assertTrue((seed_apps / app_id / "main.py").is_file())
        self.assertTrue(
            (
                project_root
                / "appstore-seed"
                / "runtime"
                / "caos_app_runtime.py"
            ).is_file()
        )


if __name__ == "__main__":
    unittest.main()
