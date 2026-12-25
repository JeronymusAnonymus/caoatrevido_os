import json,pathlib,subprocess,sys,unittest
R=pathlib.Path(__file__).resolve().parents[2]
class T(unittest.TestCase):
 def test_all(self):
  shell=(R/"os-image/config/rootfs-overlay/usr/local/bin/cao-shell").read_text()
  self.assertIn("cao-secret-terminal",shell);self.assertNotIn('Terminal C_A"),',shell)
  self.assertIn("simple_mode_enabled",shell);self.assertIn('"27", bg=self.accent',shell)
  self.assertIn("atualizacoes.html",shell)
  ply=(R/"os-image/config/rootfs-overlay/usr/share/plymouth/themes/cao/cao.script").read_text()
  self.assertIn("SetUpdateStatusFunction",ply);self.assertIn("show_line(last_line)",ply)
  out=subprocess.run([sys.executable,str(R/"os-image/config/rootfs-overlay/usr/local/bin/cao-screensaver"),"--screensaver","0.2"],capture_output=True,text=True,timeout=5)
  self.assertEqual(out.returncode,0);self.assertIn("C_A",out.stdout)
  v=json.loads((R/"os-image/VERSION.json").read_text());self.assertEqual((v["version"],v["build"]),("27.12.38",107))
if __name__=="__main__":unittest.main()
