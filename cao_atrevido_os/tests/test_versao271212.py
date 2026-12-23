import json,pathlib,unittest
R=pathlib.Path(__file__).resolve().parents[2]
class T(unittest.TestCase):
 def test_versao(self):
  v=json.loads((R/"os-image/VERSION.json").read_text()); self.assertEqual((v["version"],v["build"]),("27.12.12",81))
 def test_site(self):
  s=(R/"site/index.html").read_text(); self.assertIn("PCs com C_A OS",s); self.assertIn("opt-in",s); self.assertIn("stats-pcs",s)
  self.assertIn("loadPcStats",(R/"site/app.js").read_text())
 def test_comando_optin(self):
  s=(R/"os-image/config/rootfs-overlay/usr/local/bin/cao-estatisticas").read_text()
  self.assertIn('"enabled":False',s); self.assertNotIn("hostname",s); self.assertNotIn("mac",s.lower().replace("machine",""))
 def test_regras(self):
  r=json.loads((R/"site/realtime-database.rules.json").read_text()); self.assertIn("publicStats",r["rules"])
if __name__=="__main__": unittest.main()
