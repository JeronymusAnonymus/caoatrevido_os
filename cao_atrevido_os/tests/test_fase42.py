import importlib.util
import json
import pathlib
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[2]
BIN = ROOT / "os-image/config/rootfs-overlay/usr/local/bin"
SHELL = (BIN / "cao-shell").read_text()


def load(name):
    spec = importlib.util.spec_from_loader(name, loader=None)
    mod = importlib.util.module_from_spec(spec)
    exec(compile((BIN / name).read_text(), name, "exec"), mod.__dict__)
    return mod


class Fase42DockExternas(unittest.TestCase):
    def test_ewmh_dock_alttab(self):
        for marker in ("_NET_CLIENT_LIST", "_NET_ACTIVE_WINDOW",
                       "_NET_WM_STATE_HIDDEN", "def _poll_external",
                       "def _refresh_ext_dock",
                       "def _activate_external", "extwin:",
                       "_ext_action", "wmctrl", "xdotool"):
            self.assertIn(marker, SHELL)

    def test_glyph_e_label(self):
        sh = load("cao-shell")
        self.assertEqual(sh._ext_label("Minecraft 1.21", "java"),
                         "Minecraft")
        self.assertEqual(sh._ext_label("Lunar Client", "xterm"),
                         "Lunar")
        self.assertEqual(sh._ext_glyph("Minecraft", "java"), "⛏")
        self.assertEqual(sh._ext_glyph("Chromium", "chromium"), "◎")
        self.assertEqual(sh._ext_label("Uma Janela Muito Longa", "x"),
                         "Uma Janela ")

    def test_sem_display_nao_levanta(self):
        import os
        sh = load("cao-shell")
        old = os.environ.pop("DISPLAY", None)
        try:
            self.assertEqual(sh._ext_windows(), [])
        finally:
            if old:
                os.environ["DISPLAY"] = old

    def test_pacotes_fallback_e_versao(self):
        pkgs = (ROOT / "os-image/config/packages.txt").read_text()
        self.assertIn("\nwmctrl\n", pkgs)
        self.assertIn("\nxdotool\n", pkgs)
        v = json.loads((ROOT / "os-image/VERSION.json").read_text())
        self.assertEqual((v["version"], v["build"]), ("27.12.5", 74))


if __name__ == "__main__":
    unittest.main()
