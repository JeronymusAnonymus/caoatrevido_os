import tempfile
import tkinter as tk
import unittest
from pathlib import Path
from types import SimpleNamespace

from caoatrevido_os.desktop import DesktopShell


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
