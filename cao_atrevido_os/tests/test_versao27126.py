import json, subprocess, unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
BIN=ROOT/"os-image/config/rootfs-overlay/usr/local/bin"
class Test27126(unittest.TestCase):
    def test_version(self):
        v=json.loads((ROOT/"os-image/VERSION.json").read_text())
        self.assertEqual((v["version"],v["build"]),("27.12.8",77))
    def test_abrir_tipos(self):
        for nome,esperado in [("a.AppImage","instalar"),("a.deb","instalar"),
          ("a.exe","windows"),("a.jar","java"),("a.png","imagem"),
          ("a.pdf","pdf"),("a.mp3","audio"),("a.mp4","video")]:
            out=subprocess.run(["python3",str(BIN/"cao-abrir"),"--tipo",nome],
                capture_output=True,text=True).stdout.strip()
            self.assertEqual(out,esperado,nome)
    def test_sons_eventos(self):
        s=(BIN/"cao-sons").read_text()
        for e in ("boas-vindas","lock","desbloquear","notificacao","erro"):
            self.assertIn(e,s)
    def test_shell_lock_splash(self):
        s=(BIN/"cao-shell").read_text()
        self.assertIn("lock screen sempre",s); self.assertIn("A abrir",s)
        self.assertIn('self._som("boas-vindas")',s)
    def test_mimeapps(self):
        m=(ROOT/"os-image/config/rootfs-overlay/etc/xdg/mimeapps.list").read_text()
        self.assertIn("application/vnd.appimage=cao-abrir.desktop",m)
        self.assertIn("cao-chromium.desktop",m)
if __name__=="__main__": unittest.main()
