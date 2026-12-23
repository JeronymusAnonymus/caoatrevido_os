import json,pathlib,unittest
R=pathlib.Path(__file__).resolve().parents[2]
BIN=R/"os-image/config/rootfs-overlay/usr/local/bin"
class T(unittest.TestCase):
 def test_versao(self):
  v=json.loads((R/"os-image/VERSION.json").read_text()); self.assertGreaterEqual(v["build"],83)
 def test_comando_cao_launcher(self):
  w=(BIN/"cao-launcher").read_text()
  self.assertIn("JeronymusAnonymus/C_A-Launcher",w)
  self.assertIn("SHASUMS256.txt",w); self.assertIn("sha256",w)
  self.assertIn('"clone"',w); self.assertIn("native/launcher.ts",w)
  self.assertNotIn("api.github.com",w)
 def test_shell_e_desktop(self):
  s=(BIN/"cao-shell").read_text()
  self.assertIn('("calauncher", "⛏", "C_A Launcher")',s)
  self.assertIn("def app_calauncher(self):",s)
  self.assertIn('"cao-launcher", "abrir"',s)
  d=(R/"os-image/config/rootfs-overlay/usr/share/applications/cao-launcher.desktop").read_text()
  self.assertIn("Exec=cao-launcher abrir",d)
 def test_updater_sincroniza_desktop(self):
  u=(BIN/"cao-update").read_text()
  self.assertIn("usr/share/applications/cao-launcher.desktop",u)
 def test_docs(self):
  u=json.loads((R/"site/updates.json").read_text())
  self.assertGreaterEqual(u["atual"]["build"],83)
  self.assertIn("27.12.14",[a["versao"] for a in u["atualizacoes"]])
  for p in ("site/atualizacoes.html","os-image/config/rootfs-overlay/usr/share/cao/atualizacoes.html"):
   self.assertIn('id="versao-27.12.14"',(R/p).read_text())
  self.assertIn("build",(R/"site/descarregar.html").read_text())
if __name__=="__main__": unittest.main()
