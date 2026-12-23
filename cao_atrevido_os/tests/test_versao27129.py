import json, unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / ("os-image/config/rootfs-overlay/usr/share/plymouth/"
                 "themes/cao/cao.script")
class Test27129(unittest.TestCase):
    def test_version_e_docs(self):
        v = json.loads((ROOT / "os-image/VERSION.json").read_text())
        self.assertEqual((v["version"], v["build"]), ("27.12.9", 78))
        self.assertIn("loading", v["description"])
        u = json.loads((ROOT / "site/updates.json").read_text())
        self.assertEqual(u["atual"], {"versao": "27.12.9", "build": 78})
        for rel in ("site/atualizacoes.html",
                    "os-image/config/rootfs-overlay/usr/share/cao/"
                    "atualizacoes.html"):
            self.assertIn('id="versao-27.12.9"', (ROOT / rel).read_text())
        self.assertIn("Versão 27.12.9 · build 78",
                      (ROOT / "site/descarregar.html").read_text())
    def test_spinner_no_boot(self):
        s = SCRIPT.read_text()
        self.assertIn("Plymouth.SetRefreshFunction(refresh_callback)", s)
        self.assertIn("spinner_base.Rotate", s)
        self.assertIn("spinner_frames[spinner_index]", s)
        self.assertIn("bootlogo.png", s)          # cabeca mantem-se
        self.assertIn("display_password_callback", s)  # LUKS mantem-se
        self.assertNotIn("SetUpdateFunction", s)
    def test_updater_entrega_tema(self):
        u = (ROOT / "os-image/config/rootfs-overlay/usr/local/bin/"
             "cao-update").read_text()
        self.assertIn("usr/share/plymouth/themes/cao/cao.script", u)
        self.assertIn("update-initramfs", u)
if __name__ == "__main__":
    unittest.main()
