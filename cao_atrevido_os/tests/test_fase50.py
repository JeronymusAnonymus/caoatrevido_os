import importlib.util,json,os,pathlib,tempfile,unittest
ROOT=pathlib.Path(__file__).resolve().parents[2]
BIN=ROOT/"os-image/config/rootfs-overlay/usr/local/bin"
def load(name):
    spec=importlib.util.spec_from_loader(name,loader=None); mod=importlib.util.module_from_spec(spec)
    exec(compile((BIN/name).read_text(),name,"exec"),mod.__dict__); return mod
class Fase50(unittest.TestCase):

    def test_loja(self):
        m=load("cao-loja-real")
        self.assertIn("vlc",m.CATALOGO)
        self.assertEqual(m.comando("instalar","vlc"),["sudo","apt-get","install","-y","vlc"])
        self.assertEqual(m.main(["instalar","vlc"]),0)
        self.assertEqual(m.main(["instalar","inexistente"]),2)

    def test_shell_e_versao(self):
        s=(BIN/"cao-shell").read_text()
        self.assertIn("lojareal",s); self.assertIn("cao-loja-real",s)
        v=json.loads((ROOT/"os-image/VERSION.json").read_text())
        self.assertEqual((v["version"],v["build"]),("27.12.5", 74))
if __name__=="__main__": unittest.main()
