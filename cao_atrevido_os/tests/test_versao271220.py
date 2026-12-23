import json, unittest
from pathlib import Path
R = Path(__file__).resolve().parents[2]
SHELL = (R/"os-image/config/rootfs-overlay/usr/local/bin/cao-shell").read_text()
LAUNCHER = (R/"os-image/config/rootfs-overlay/usr/local/bin/cao-launcher").read_text()

class T(unittest.TestCase):
    def test_dock_never_empty(self):
        for needle in ("ESSENTIAL_DOCK", "dock_pinned", "_dock_fallback",
                       "_dock_retry", "CAO_SAFE_DESKTOP"):
            self.assertIn(needle, SHELL)
        for app in ("ficheiros", "definicoes", "terminal", "chrome",
                    "pixlet", "calauncher", "launchpad"):
            self.assertIn(f'("{app}"', SHELL)
        # etiquetas com contraste do tema, nao branco fixo
        self.assertIn("fg=TEXT", SHELL)
    def test_launcher_native_app(self):
        # 27.12.22: janela nativa Tkinter, sem Chromium --app/HTML
        self.assertIn("native/gui.py", LAUNCHER)
        self.assertNotIn("--app=", LAUNCHER)
        self.assertIn("C_A-Launcher", LAUNCHER)
        self.assertIn("janela nativa", LAUNCHER)
        self.assertIn("C_A-Launcher-linux-x64", LAUNCHER)
        self.assertIn("install_binary", LAUNCHER)
        self.assertIn("open_binary", LAUNCHER)
        desk = (R/"os-image/config/rootfs-overlay/usr/share/applications/cao-launcher.desktop").read_text()
        self.assertIn("StartupWMClass=C_A-Launcher", desk)
    def test_version_docs(self):
        v = json.loads((R/"os-image/VERSION.json").read_text())
        self.assertGreaterEqual(v["build"], 89)
        self.assertIn("27.12.20", (R/"site/atualizacoes.html").read_text())
        self.assertIn("27.12.20", (R/"os-image/config/rootfs-overlay/usr/share/cao/atualizacoes.html").read_text())

if __name__ == "__main__":
    unittest.main()
