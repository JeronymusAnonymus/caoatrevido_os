import importlib.util,json,os,pathlib,tempfile,unittest
ROOT=pathlib.Path(__file__).resolve().parents[2]
BIN=ROOT/"os-image/config/rootfs-overlay/usr/local/bin"
def load(name):
    spec=importlib.util.spec_from_loader(name,loader=None); mod=importlib.util.module_from_spec(spec)
    exec(compile((BIN/name).read_text(),name,"exec"),mod.__dict__); return mod
class Fase49(unittest.TestCase):

    def test_ficheiros(self):
        with tempfile.TemporaryDirectory() as td:
            os.environ["CAO_HOME"]=td; base=pathlib.Path(td)
            (base/"a.txt").write_text("igual"); (base/"b.txt").write_text("igual")
            (base/"c.bin").write_bytes(b"x"*10)
            m=load("cao-ficheiros-pro")
            self.assertEqual(len(m.duplicados(td)),1)
            self.assertEqual(m.grandes(td)[0][0].name,"c.bin")
            plano=m.renomear(td,"foto"); self.assertTrue(plano)
            self.assertEqual(m.main(["favorito",str(base/"a.txt")]),0)
            del os.environ["CAO_HOME"]

    def test_shell_e_versao(self):
        s=(BIN/"cao-shell").read_text()
        self.assertIn("ficheirospro",s); self.assertIn("cao-ficheiros-pro",s)
        v=json.loads((ROOT/"os-image/VERSION.json").read_text())
        self.assertEqual((v["version"],v["build"]),("27.12.5", 74))
if __name__=="__main__": unittest.main()
