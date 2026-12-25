import json, pathlib, unittest
R = pathlib.Path(__file__).resolve().parents[2]
BIN = R / "os-image/config/rootfs-overlay/usr/local/bin"
class T(unittest.TestCase):
    def test_desligar_ignora_inibidores(self):
        shell = (BIN / "cao-shell").read_text()
        # bypass: systemctl -i primeiro (loginctl nao aceita -i)
        self.assertIn('["systemctl", action, "-i"]', shell)
        self.assertIn('["sudo", "systemctl", action, "-i"]', shell)
        self.assertNotIn('["loginctl", action, "-i"]', shell)
        self.assertNotIn('["systemctl", action],', shell)
        upd = (BIN / "cao-update").read_text()
        self.assertIn('["systemctl", "reboot", "-i"]', upd)
        rec = (BIN / "cao-recuperar").read_text()
        self.assertIn('["systemctl","reboot","-i"]', rec)
        v = json.loads((R / "os-image/VERSION.json").read_text())
        self.assertEqual((v["version"], v["build"]), ("27.12.38", 107))
        self.assertIn("inibidores", v["description"])
    def test_instalador_leve(self):
        bat = (R / "instalar-ca-os.bat").read_bytes()
        self.assertIn(b"\r\n", bat)  # CRLF para o Windows
        self.assertIn(b"rufus.ie", bat.lower())
        self.assertIn(b"SHA256", bat)
        sh = (R / "instalar-ca-os.sh").read_text()
        self.assertIn("iso-latest", sh)
        self.assertIn("sha256", sh.lower())
        self.assertTrue((R / "INSTALAR-CA-OS.md").exists())
        dl = (R / "site/descarregar.html").read_text()
        self.assertIn("instalar-ca-os.bat", dl)
        self.assertIn("instalar-ca-os.sh", dl)
if __name__ == "__main__":
    unittest.main()
