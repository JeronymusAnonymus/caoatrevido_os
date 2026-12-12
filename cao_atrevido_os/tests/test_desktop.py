import tempfile
import tkinter as tk
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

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
        # pip is the installer itself, so it is not in
        # requirements.txt — but the setup upgrades it before
        # installing the requirements, and the upgrade must not fail
        # the setup if it fails (the requirements install follows
        # whatever the upgrade's exit code was).
        self.assertIn("--upgrade pip", setup_script)
        self.assertIn('"pip-upgrade"', setup_script)
        self.assertLess(
            setup_script.index("--upgrade pip"),
            setup_script.index("pip install --disable-pip-version-check -r"),
        )


class DesktopCatalogTests(unittest.TestCase):
    def test_notification_hub_reflects_available_os_update(self):
        desktop = DesktopShell.__new__(DesktopShell)
        desktop.backend = SimpleNamespace(
            os_update_available=True,
            os_update_commit="a" * 40,
            os_update_error="",
            os_update_check_completed=True,
            safe_mode=False,
        )
        desktop.notification_button = Mock()
        desktop.notification_status = Mock()
        desktop.notification_update_button = Mock()

        desktop._refresh_notification_hub()

        desktop.notification_button.configure.assert_called_once_with(
            text="Notificações (1)"
        )
        desktop.notification_status.set.assert_called_once()
        self.assertIn(
            "aaaaaaa",
            desktop.notification_status.set.call_args.args[0],
        )
        desktop.notification_update_button.configure.assert_called_once_with(
            state=tk.NORMAL
        )

    def test_notification_hub_blocks_available_update_in_safe_mode(self):
        desktop = DesktopShell.__new__(DesktopShell)
        desktop.backend = SimpleNamespace(
            os_update_available=True,
            os_update_commit="a" * 40,
            os_update_error="",
            os_update_check_completed=True,
            safe_mode=True,
        )
        desktop.notification_button = Mock()
        desktop.notification_status = Mock()
        desktop.notification_update_button = Mock()
        desktop.root = object()
        desktop.on_update = Mock()

        desktop._refresh_notification_hub()

        desktop.notification_update_button.configure.assert_called_once_with(
            state=tk.DISABLED
        )
        self.assertIn(
            "modo de segurança",
            desktop.notification_status.set.call_args.args[0],
        )
        with patch("caoatrevido_os.desktop.messagebox.showwarning") as showwarning:
            desktop._request_os_update()

        showwarning.assert_called_once()
        desktop.on_update.assert_not_called()

    def test_notification_hub_uses_account_language(self):
        desktop = DesktopShell.__new__(DesktopShell)
        desktop.backend = SimpleNamespace(
            language="en",
            os_update_available=True,
            os_update_commit="a" * 40,
            os_update_error="",
            os_update_check_completed=True,
            safe_mode=False,
        )
        desktop.notification_button = Mock()
        desktop.notification_status = Mock()
        desktop.notification_update_button = Mock()

        desktop._refresh_notification_hub()

        desktop.notification_button.configure.assert_called_once_with(
            text="Notifications (1)"
        )

    def test_desktop_t_falls_back_to_portuguese_without_language(self):
        desktop = DesktopShell.__new__(DesktopShell)
        desktop.backend = SimpleNamespace()
        self.assertEqual(desktop.t("desktop_settings"), "Definições")
        self.assertEqual(desktop.t("desktop_shutdown"), "Desligar")

    def test_visible_app_entries_translate_builtin_names(self):
        desktop = DesktopShell.__new__(DesktopShell)
        desktop.backend = SimpleNamespace(
            language="en",
            app_store=Mock(installed_apps=lambda: {}),
        )
        desktop.is_admin_account = True

        entries = dict(
            (app_id, (name, label))
            for app_id, name, label, _method in desktop._visible_app_entries()
        )

        self.assertEqual(entries["files"], ("Files", "Files\nExplorer"))
        self.assertEqual(entries["notes"], ("Notes", "Notes\nbbEditor"))
        self.assertEqual(
            entries["settings"], ("Settings", "Settings\nSystem")
        )
        self.assertEqual(
            entries["app_publisher"], ("Publish app", "Publish\napp")
        )
        # Proper names do not translate.
        self.assertEqual(entries["app_store"][0], "App Store")
        self.assertEqual(entries["pixlet"][0], "Pixlet-Go Browser")

    def test_visible_app_entries_stay_portuguese_without_language(self):
        desktop = DesktopShell.__new__(DesktopShell)
        desktop.backend = SimpleNamespace(
            app_store=Mock(installed_apps=lambda: {}),
        )
        desktop.is_admin_account = True

        entries = dict(
            (app_id, (name, label))
            for app_id, name, label, _method in desktop._visible_app_entries()
        )

        self.assertEqual(entries["files"], ("Ficheiros", "Ficheiros\nExplorador"))
        self.assertEqual(entries["settings"], ("Definições", "Definições\nSistema"))

    def test_desktop_catalog_lists_only_builtins_and_store_apps_come_from_installs(self):
        # The desktop catalog is built-ins only now: a store app is
        # not listed (and not launchable) until it is actually
        # downloaded into the local apps directory.
        self.assertEqual(
            {entry[0] for entry in APP_CATALOG},
            {
                "files",
                "notes",
                "pixlet",
                "terminal",
                "settings",
                "app_store",
                "app_publisher",
            },
        )
        self.assertEqual(len({app_id for app_id, *_rest in APP_CATALOG}), len(APP_CATALOG))
        for _app_id, _name, _label, launcher in APP_CATALOG:
            self.assertTrue(callable(getattr(DesktopShell, launcher)))
        self.assertEqual(len(STORE_CATALOG), 19)
        self.assertTrue(
            {entry[0] for entry in APP_CATALOG}.isdisjoint(
                {app.app_id for app in STORE_CATALOG}
            )
        )
        self.assertIn("app_store", {entry[0] for entry in APP_CATALOG})
        self.assertIn("app_publisher", {entry[0] for entry in APP_CATALOG})

    def test_app_publisher_is_only_in_the_admin_desktop_catalog(self):
        desktop = DesktopShell.__new__(DesktopShell)
        desktop.backend = SimpleNamespace(
            app_store=SimpleNamespace(installed_apps=lambda: {}),
            output_fn=lambda _message: None,
        )
        desktop.is_admin_account = False

        self.assertNotIn(
            "app_publisher",
            {entry[0] for entry in desktop._visible_app_entries()},
        )

        desktop.is_admin_account = True
        self.assertIn(
            "app_publisher",
            {entry[0] for entry in desktop._visible_app_entries()},
        )

    def test_app_publisher_uses_the_entered_github_token_without_firebase_function(self):
        desktop = DesktopShell.__new__(DesktopShell)
        desktop.backend = SimpleNamespace(_is_admin_account=lambda: True)
        status_updates = []
        desktop.app_publisher_status = SimpleNamespace(set=status_updates.append)
        desktop.root = SimpleNamespace(
            after=lambda _delay, callback, *args: callback(*args)
        )
        package = object()

        with patch("caoatrevido_os.desktop.load_app_package", return_value=package), patch(
            "caoatrevido_os.desktop.publish_app_package",
            return_value={
                "appId": "community_app",
                "version": "1.0.0",
                "commit": "a" * 40,
            },
        ) as publish, patch("caoatrevido_os.desktop.messagebox.showerror") as showerror:
            desktop._publish_app_package(Path("package.zip"), "ghp_temporary_token")

        publish.assert_called_once_with(package, "ghp_temporary_token")
        self.assertIn("Publicada community_app 1.0.0", status_updates[-1])
        showerror.assert_not_called()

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

    def test_fresh_profile_sees_zero_store_apps(self):
        # A fresh profile has nothing installed: the Start menu and
        # the desktop show the built-ins only — no store app appears
        # (or can be launched) before it is downloaded.
        desktop = DesktopShell.__new__(DesktopShell)
        desktop.backend = SimpleNamespace(
            app_store=SimpleNamespace(installed_apps=lambda: {}),
            output_fn=lambda _message: None,
        )
        desktop.is_admin_account = False

        entries = desktop._visible_app_entries()
        self.assertTrue(
            {entry[0] for entry in entries}.isdisjoint(
                {app.app_id for app in STORE_CATALOG}
            )
        )
        self.assertEqual(
            {entry[0] for entry in entries},
            {"files", "notes", "pixlet", "terminal", "settings", "app_store"},
        )

    def test_builtin_store_app_launchers_are_gone(self):
        # The built-in Tk implementations of the store apps are gone:
        # the apps only exist as downloads from the App Store now.
        for launcher in (
            "_open_calculator",
            "_open_codepode",
            "_open_games",
            "_open_calendar",
            "_open_tasks",
            "_open_timer",
            "_open_pomodoro",
            "_open_stopwatch",
            "_open_converter",
            "_open_colors",
            "_open_text_stats",
            "_open_random",
            "_open_system_info",
            "_open_image_viewer",
            "_open_paixel",
        ):
            self.assertFalse(hasattr(DesktopShell, launcher), launcher)

    def test_hex_color_helper_validates_values(self):
        # The countdown duration helper went away with the built-in
        # timer/pomodoro: those are store apps now.
        self.assertTrue(DesktopShell._is_hex_color("#a1B2c3"))
        self.assertFalse(DesktopShell._is_hex_color("#12xyz0"))
        self.assertFalse(DesktopShell._is_hex_color("blue"))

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


class DesktopAccentTests(unittest.TestCase):
    """The desktop accent is the account's premium profile color."""

    def _shell(self, backend):
        desktop = DesktopShell.__new__(DesktopShell)
        desktop.backend = backend
        desktop.desktop_settings = {}
        desktop._palette_values = None
        return desktop

    def test_apply_palette_uses_the_premium_profile_color(self):
        desktop = self._shell(
            SimpleNamespace(premium_accent_hex=lambda: "#8b5cf6")
        )
        desktop._apply_palette()
        self.assertEqual(desktop.ACCENT, "#8b5cf6")

    def test_apply_palette_keeps_the_default_without_a_premium_color(self):
        # A backend without the premium method (or with no color)
        # keeps the default blue — free and Starter users never get
        # a custom accent on the desktop.
        desktop = self._shell(SimpleNamespace())
        desktop._apply_palette()
        self.assertEqual(desktop.ACCENT, "#3478f6")
        desktop = self._shell(
            SimpleNamespace(premium_accent_hex=lambda: None)
        )
        desktop._apply_palette()
        self.assertEqual(desktop.ACCENT, "#3478f6")

    def test_premium_tier_and_accent_key_helpers(self):
        desktop = self._shell(
            SimpleNamespace(
                premium_tier="premium",
                profile={"accentColor": "roxo"},
            )
        )
        self.assertEqual(desktop._premium_tier(), "premium")
        self.assertEqual(desktop._premium_accent_key(), "roxo")
        desktop = self._shell(SimpleNamespace())
        self.assertEqual(desktop._premium_tier(), "free")
        self.assertEqual(desktop._premium_accent_key(), "laranja")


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
