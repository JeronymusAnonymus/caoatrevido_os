import json,os,subprocess,sys,tempfile,unittest
from pathlib import Path
R=Path(__file__).resolve().parents[2]
class T(unittest.TestCase):
 def test_versao(self):
  v=json.loads((R/"os-image/VERSION.json").read_text())
  self.assertEqual((v["version"],v["build"]),("27.12.5", 74))
 def test_jogos_offline_novos(self):
  j=(R/"site/app/jogos.js").read_text()
  for t in ("simonGame","reflexoGame","Simon","Reflexo"): self.assertIn(t,j)
  self.assertNotIn("fetch(",j)
  self.assertIn("cao-app-v35",(R/"site/app/sw.js").read_text())
 def test_acessibilidade(self):
  with tempfile.TemporaryDirectory() as d:
   env=dict(os.environ,CAO_ACESSIBILIDADE_CONFIG=d+"/a.json",HOME=d)
   cmd=[sys.executable,str(R/"os-image/config/rootfs-overlay/usr/local/bin/cao-acessibilidade")]
   r=subprocess.run(cmd+["texto","1.25"],capture_output=True,text=True,env=env)
   self.assertEqual(r.returncode,0,r.stderr); self.assertIn("x1.25",r.stdout)
   r=subprocess.run(cmd+["cursor","48"],capture_output=True,text=True,env=env)
   self.assertIn("48px",r.stdout)
   r=subprocess.run(cmd+["estado"],capture_output=True,text=True,env=env)
   self.assertIn("Texto x1.25",r.stdout)
   r=subprocess.run(cmd+["texto","9"],capture_output=True,text=True,env=env)
   self.assertEqual(r.returncode,2)
 def test_documentacao(self):
  self.assertIn("Versão 27.3",(R/"site/atualizacoes.html").read_text())
  d=json.loads((R/"site/updates.json").read_text())
  self.assertEqual([a for a in d["atualizacoes"] if a.get("versao")=="27.3"][0]["versao"],"27.3")
if __name__=="__main__":unittest.main()
