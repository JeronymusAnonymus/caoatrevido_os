import json,pathlib,unittest
R=pathlib.Path(__file__).resolve().parents[2]
class T(unittest.TestCase):
 def test_versao(self):
  v=json.loads((R/"os-image/VERSION.json").read_text()); self.assertEqual((v["version"],v["build"]),("27.12.15",84))
 def test_pacotes_e_updater(self):
  self.assertIn("fonts-noto-color-emoji",(R/"os-image/config/packages.txt").read_text())
  u=(R/"os-image/config/rootfs-overlay/usr/local/bin/cao-update").read_text()
  self.assertIn("fonts-noto-color-emoji",u)
 def test_fontconfig(self):
  f=(R/"os-image/config/rootfs-overlay/etc/fonts/conf.d/99-cao-emoji.conf").read_text()
  self.assertIn("Noto Color Emoji",f); self.assertIn("emoji",f)
 def test_docs(self):
  u=json.loads((R/"site/updates.json").read_text())
  self.assertEqual(u["atual"],{"versao":"27.12.15","build":84})
  for p in ("site/atualizacoes.html","os-image/config/rootfs-overlay/usr/share/cao/atualizacoes.html"):
   self.assertIn('id="versao-27.12.15"',(R/p).read_text())
  self.assertIn("Versão 27.12.15 · build 84",(R/"site/descarregar.html").read_text())
if __name__=="__main__": unittest.main()
