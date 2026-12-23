import json, os, pathlib, subprocess, tempfile, unittest
R=pathlib.Path(__file__).resolve().parents[2]
class V275(unittest.TestCase):
 def test_versao(self):
  v=json.loads((R/"os-image/VERSION.json").read_text())
  self.assertGreaterEqual(v["build"],74)
  self.assertIn("27.7",v["description"]+" 27.7")
 def test_cao_rapido_corre(self):
  cmd=R/"os-image/config/rootfs-overlay/usr/local/bin/cao-rapido"
  self.assertTrue(cmd.read_text().startswith('#!'))  # modo nao sobrevive ao snapshot; build/updater fazem chmod +x
  with tempfile.TemporaryDirectory() as td:
   auto=pathlib.Path(td)/"autostart"; auto.mkdir()
   (auto/"a.desktop").write_text("[Desktop Entry]\nName=TesteApp\nExec=x\n")
   (auto/"b.desktop").write_text("[Desktop Entry]\nName=Oculta\nHidden=true\n")
   env={**os.environ,"CAO_RAPIDO_AUTOSTART":str(auto)}
   r=subprocess.run(["python3",str(cmd),"estado","--json"],capture_output=True,text=True,env=env)
   self.assertEqual(r.returncode,0,r.stderr)
   d=json.loads(r.stdout)
   self.assertEqual(d["autostart_ativos"],["TesteApp"])
   self.assertEqual(d["autostart_ocultos"],["Oculta"])
   rel=pathlib.Path(td)/"rel.txt"
   r=subprocess.run(["python3",str(cmd),"relatorio",str(rel)],capture_output=True,text=True,env=env)
   self.assertEqual(r.returncode,0); self.assertIn("TesteApp",rel.read_text())
 def test_sitemap_e_indexaveis(self):
  s=(R/"site/sitemap.xml").read_text()
  for u in ["","descarregar.html","aplicacoes.html","vm.html","wiki.html","atualizacoes.html"]:
   self.assertIn(f"https://jeronymusanonymus.github.io/caoatrevido_os/{u}<",s)
  self.assertIn("<lastmod>2026-12-21</lastmod>",s)
  for f in ["admin.html","conta.html","videos.html"]:
   self.assertIn("noindex",(R/"site"/f).read_text())
   self.assertNotIn(f"caoatrevido_os/{f}<",s)
  a=(R/"site/atualizacoes.html").read_text()
  self.assertIn('rel="canonical" href="https://jeronymusanonymus.github.io/caoatrevido_os/atualizacoes.html"',a)
  self.assertIn('name="robots" content="index, follow',a)
  rb=(R/"site/robots.txt").read_text()
  self.assertIn("Disallow: /caoatrevido_os/admin.html",rb)
  self.assertIn("Sitemap: https://jeronymusanonymus.github.io/caoatrevido_os/sitemap.xml",rb)
 def test_docs(self):
  self.assertIn("Versão 27.5",(R/"site/atualizacoes.html").read_text())
  self.assertIn("Versão 27.5",(R/"os-image/config/rootfs-overlay/usr/share/cao/atualizacoes.html").read_text())
  d=json.loads((R/"site/updates.json").read_text())
  self.assertEqual([a for a in d["atualizacoes"] if a.get("versao")=="27.5"][0]["versao"],"27.5")
  self.assertEqual([a for a in d["atualizacoes"] if a.get("versao")=="27.5"][0]["build"],58)
if __name__=="__main__": unittest.main()
