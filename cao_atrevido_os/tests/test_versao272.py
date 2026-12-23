import json,unittest
from pathlib import Path
R=Path(__file__).resolve().parents[2]
class T(unittest.TestCase):
 def test_versao(self):
  v=json.loads((R/"os-image/VERSION.json").read_text())
  self.assertEqual((v["version"],v["build"]),("27.12.5", 74))
 def test_updater_gui_sem_terminal(self):
  sh=(R/"os-image/config/rootfs-overlay/usr/local/bin/cao-shell").read_text()
  self.assertIn("C_A Update grafico estilo macOS",sh)
  self.assertIn("PROGRESSO",sh);self.assertIn("atualizacoes.html",sh)
  self.assertIn('app_definicoes("update")',sh)
  up=(R/"os-image/config/rootfs-overlay/usr/local/bin/cao-update").read_text()
  self.assertIn('"info"',up);self.assertIn("--progresso",up)
  self.assertIn("CHANGELOG_URL",up)
 def test_documentacao_todas(self):
  page=(R/"site/atualizacoes.html").read_text()
  for t in ("Versão 27.2","Versão 27.1","Versão 27.0","Fase 52","Fase 1"):
   self.assertIn(t,page)
  data=json.loads((R/"site/updates.json").read_text())
  self.assertGreaterEqual(len(data["atualizacoes"]),55)
  self.assertTrue((R/"os-image/config/rootfs-overlay/usr/share/cao/atualizacoes.html").exists())
if __name__=="__main__":unittest.main()
