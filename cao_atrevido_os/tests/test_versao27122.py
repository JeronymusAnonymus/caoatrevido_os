import json, subprocess, sys, unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
class PixletGo27122(unittest.TestCase):
    def test_version(self):
        v=json.loads((ROOT/'os-image/VERSION.json').read_text())
        self.assertGreaterEqual(v['build'],71)
        self.assertIn('browser criado em Python pelo Miguel',(ROOT/'site/atualizacoes.html').read_text())
    def test_shell_nao_abre_site(self):
        s=(ROOT/'os-image/config/rootfs-overlay/usr/local/bin/cao-shell').read_text()
        self.assertNotIn('--app=https://pixlet.netlify.app/',s)
        self.assertIn('cao-pixlet-go',s)
    def test_comando_existe_e_ajuda(self):
        cmd=ROOT/'os-image/config/rootfs-overlay/usr/local/bin/cao-pixlet-go'
        self.assertTrue(cmd.is_file())
        out=subprocess.run([sys.executable,str(cmd),'ajuda'],capture_output=True,text=True,timeout=20)
        self.assertEqual(out.returncode,0,out.stderr)
        self.assertIn('browser criado em Python pelo Miguel',out.stdout)
        self.assertIn('qt_browser.py',cmd.read_text())
    def test_docs(self):
        for p in ['site/atualizacoes.html','os-image/config/rootfs-overlay/usr/share/cao/atualizacoes.html','site/updates.json']:
            self.assertIn('27.12.2',(ROOT/p).read_text())
if __name__=='__main__': unittest.main()
