import tempfile
import tkinter as tk
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from caoatrevido_os.app_store import AppStoreManager, InstalledApp, STORE_CATALOG
from caoatrevido_os.desktop import APP_CATALOG, DesktopShell


class MojanglesAssetTests(unittest.TestCase):
    def test_font_asset_is_included_with_license_and_windows_user_installer(self):
        project_root = Path(__file__).resolve().parents[1]
        fonts = project_root / "assets" / "fonts"
        font = fonts / "mojangles-v2.otf"
        license_text = (fonts / "OFL.txt").read_text(encoding="utf-8")
        notice = (fonts / "NOTICE.txt").read_text(encoding="utf-8")
        setup_script = (project_root / "RUN_THIS_FIRST.ps1").read_text(encoding="utf-8")

        self.assertGreater(font.stat().st_size, 0)
        self.assertIn("SIL OPEN FONT LICENSE Version 1.1", license_text)
        self.assertIn("Copyright (c) 2025, PhuWorks", notice)
        self.assertIn("assets\\fonts\\mojangles-v2.otf", setup_script)
        self.assertIn("Microsoft\\Windows NT\\CurrentVersion\\Fonts", setup_script)


class DesktopCatalogTests(unittest.TestCase):
    def test_desktop_catalog_has_more_than_ten_new_apps_and_unique_launchers(self):
        additions = APP_CATALOG[8:]
        self.assertGreater(len(additions), 10)
        self.assertEqual(len({app_id for app_id, *_rest in APP_CATALOG}), len(APP_CATALOG))
        for _app_id, _name, _label, launcher in APP_CATALOG:
            self.assertTrue(callable(getattr(DesktopShell, launcher)))
        self.assertEqual(len(STORE_CATALOG), 15)
        self.assertIn("app_store", {entry[0] for entry in APP_CATALOG})

    def test_caourl_opens_only_a_valid_workspace_url(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            workspace = Path(temporary_directory) / "workspace"
            workspace.mkdir()
            shortcut = workspace / "site.caourl"
            shortcut.write_text("https://example.com\n", encoding="utf-8")
            opened = []
            desktop = DesktopShell.__new__(DesktopShell)
            desktop.workspace = workspace
            desktop.backend = SimpleNamespace(
                browser_open=lambda url: opened.append(url) or True
            )

            desktop._open_caourl(shortcut)

            self.assertEqual(opened, ["https://example.com"])

            shortcut.write_text("file:///etc/passwd", encoding="utf-8")
            with patch("caoatrevido_os.desktop.messagebox.showerror") as showerror:
                desktop._open_caourl(shortcut)
            self.assertEqual(opened, ["https://example.com"])
            showerror.assert_called_once()

    def test_installed_store_app_replaces_its_builtin_desktop_entry(self):
        desktop = DesktopShell.__new__(DesktopShell)
        desktop.backend = SimpleNamespace(
            app_store=SimpleNamespace(
                installed_apps=lambda: {
                    "calculator": InstalledApp(
                        "calculator",
                        "Calculadora comunitária",
                        "2.0",
                        "a" * 40,
                        "main.py",
                    )
                }
            ),
            output_fn=lambda _message: None,
        )

        entries = desktop._visible_app_entries()
        calculator_entries = [
            entry for entry in entries if entry[0] == "calculator"
        ]

        self.assertEqual(
            calculator_entries,
            [
                (
                    "calculator",
                    "Calculadora comunitária",
                    "Calculadora comunitária",
                    "_launch_store_app",
                )
            ],
        )

    def test_color_and_duration_helpers_validate_and_format_values(self):
        self.assertTrue(DesktopShell._is_hex_color("#a1B2c3"))
        self.assertFalse(DesktopShell._is_hex_color("#12xyz0"))
        self.assertFalse(DesktopShell._is_hex_color("blue"))
        self.assertEqual(DesktopShell._format_duration(3661), "61:01")

    def test_desktop_settings_load_taskbar_and_theme_preferences(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            settings_path = Path(temporary_directory) / "settings.json"
            settings_path.write_text(
                '{"theme":"light","accent":"#ff8800",'
                '"taskbar_position":"top","taskbar_size":"large",'
                '"taskbar_alignment":"left","desktop_icon_size":"small"}',
                encoding="utf-8",
            )
            desktop = DesktopShell.__new__(DesktopShell)
            desktop.settings_path = settings_path
            desktop.backend = SimpleNamespace(output_fn=lambda _message: None)

            self.assertEqual(
                desktop._load_desktop_settings(),
                {
                    "theme": "light",
                    "accent": "#ff8800",
                    "taskbar_position": "top",
                    "taskbar_size": "large",
                    "taskbar_alignment": "left",
                    "desktop_icon_size": "small",
                },
            )


class DesktopImageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        try:
            cls.root = tk.Tk()
        except tk.TclError as error:
            raise unittest.SkipTest("Tk display unavailable: " + str(error))
        cls.root.withdraw()

    @classmethod
    def tearDownClass(cls):
        cls.root.destroy()

    def test_explorer_icon_button_reserves_the_full_icon_size(self):
        project_root = Path(__file__).resolve().parents[1]
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            workspace = root / "workspace"
            workspace.mkdir()
            backend = SimpleNamespace(
                workspace_path=workspace,
                data_path=root / "data",
                project_root=project_root,
                output_fn=lambda _message: None,
                firebase_client=None,
                current_user_email="",
                current_user_id="",
                app_store=AppStoreManager(root / "data" / "apps" / "store"),
            )

            desktop = DesktopShell(self.root, backend, lambda: None, lambda: None)
            self.root.update_idletasks()

            self.assertIsNotNone(desktop.explorer_button)
            self.assertGreaterEqual(desktop.explorer_icon.width(), 150)
            self.assertGreaterEqual(
                desktop.explorer_button.winfo_reqwidth(),
                desktop.explorer_icon.width(),
            )
            desktop_icons = [
                widget.cget("text")
                for widget in desktop.explorer_button.master.winfo_children()
            ]
            start_menu_apps = [
                widget.cget("text")
                for widget in desktop.start_menu.winfo_children()
                if isinstance(widget, tk.Button)
            ]
            self.assertIn("Pixlet-Go\nBrowser", desktop_icons)
            self.assertIn("Pixlet-Go Browser", start_menu_apps)
            desktop.destroy()

    def test_jpeg_wallpaper_is_fitted_to_the_desktop_size(self):
        try:
            from PIL import Image
        except ImportError:
            self.skipTest("Pillow is not installed")

        with tempfile.TemporaryDirectory() as temporary_directory:
            path = Path(temporary_directory) / "wallpaper.jpg"
            Image.new("RGB", (800, 600), color="blue").save(path)
            desktop = DesktopShell.__new__(DesktopShell)
            desktop.root = self.root

            image, anchor, position = desktop._create_wallpaper_image(
                str(path),
                640,
                360,
            )

            self.assertEqual((image.width(), image.height()), (640, 360))
            self.assertEqual(anchor, tk.NW)
            self.assertEqual(position, (0, 0))
