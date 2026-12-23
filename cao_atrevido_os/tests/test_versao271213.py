import json,pathlib,unittest
R=pathlib.Path(__file__).resolve().parents[2]
class T(unittest.TestCase):
 def test_versao(self):
  v=json.loads((R/"os-image/VERSION.json").read_text()); self.assertGreaterEqual(v["build"],82)
  self.assertIn('id="versao-27.12.13"',(R/"site/atualizacoes.html").read_text())
 def test_wrapper(self):
  w=(R/"os-image/config/rootfs-overlay/usr/local/bin/cao-chromium").read_text()
  self.assertIn("--password-store=gnome-libsecret",w); self.assertIn("WebAuthenticationConditionalUI",w)
 def test_keyring_e_pacotes(self):
  x=(R/"os-image/config/rootfs-overlay/home/cao/.xinitrc").read_text(); self.assertIn("gnome-keyring-daemon --start",x)
  p=(R/"os-image/config/packages.txt").read_text().split()
  for pkg in ["gnome-keyring","libsecret-1-0","xdg-desktop-portal"]: self.assertIn(pkg,p)
  u=(R/"os-image/config/rootfs-overlay/usr/local/bin/cao-update").read_text(); self.assertIn("gnome-keyring",u)
 def test_shell_usa_wrapper(self):
  s=(R/"os-image/config/rootfs-overlay/usr/local/bin/cao-shell").read_text(); self.assertIn('"cao-chromium"',s)
if __name__=="__main__": unittest.main()
