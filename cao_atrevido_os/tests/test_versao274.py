import json, pathlib, unittest
R=pathlib.Path(__file__).resolve().parents[2]
class V274(unittest.TestCase):
 def test_versao(self):
  v=json.loads((R/"os-image/VERSION.json").read_text())
  self.assertEqual((v["version"],v["build"]),("27.12.5", 74))
 def test_grub_iso_so_bootlogo(self):
  t=(R/"os-image/config/grub.cfg").read_text()
  self.assertIn("keystatus --shift",t); self.assertIn("set timeout=0",t)
  self.assertIn("loglevel=0",t); self.assertIn("systemd.show_status=false",t)
  self.assertNotIn("console=ttyS0",t.split("Recuperacao")[0])
  self.assertIn("cao.mode=recovery",t)  # recuperação continua
 def test_instalador_e_updater(self):
  i=(R/"os-image/config/rootfs-overlay/usr/local/bin/cao-instalar").read_text()
  self.assertIn("GRUB_TIMEOUT_VAL=0",i); self.assertIn("GRUB_STYLE_VAL=hidden",i)
  self.assertIn("GRUB_RECORDFAIL_TIMEOUT=5",i); self.assertNotIn("console=ttyS0",i)
  u=(R/"os-image/config/rootfs-overlay/usr/local/bin/cao-update").read_text()
  self.assertIn('"GRUB_TIMEOUT": "0"',u); self.assertIn("hidden",u)
  self.assertIn("loglevel=0",u); self.assertIn("ShowDelay=0",u)
 def test_design_bootlogo(self):
  s=(R/"os-image/config/rootfs-overlay/usr/share/plymouth/themes/cao/cao.script").read_text()
  self.assertIn("SetBackgroundTopColor(0, 0, 0)",s)
  self.assertIn("Window.GetHeight() / 2 - logo.GetHeight() / 2",s)
  self.assertNotIn("C_A OS\", 1, 1, 1",s); self.assertIn("Sans 11",s)
 def test_50_barreiras(self):
  s=(R/"os-image/config/rootfs-overlay/usr/local/bin/cao-seguranca").read_text()
  self.assertIn("def barreiras()",s); self.assertIn("len(B) == 50",s)
  self.assertIn("Nada disto torna o sistema inviolavel",s)
  self.assertTrue((R/"os-image/config/rootfs-overlay/etc/sysctl.d/99-cao-seguranca.conf").exists())
 def test_docs(self):
  self.assertIn("Versão 27.4",(R/"site/atualizacoes.html").read_text())
  self.assertIn("Versão 27.4",(R/"os-image/config/rootfs-overlay/usr/share/cao/atualizacoes.html").read_text())
  d=json.loads((R/"site/updates.json").read_text())
  self.assertEqual([a for a in d["atualizacoes"] if a.get("versao")=="27.4"][0]["versao"],"27.4")
if __name__=="__main__": unittest.main()
