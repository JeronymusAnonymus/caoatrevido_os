import importlib.util,json,os,pathlib,tempfile,unittest
ROOT=pathlib.Path(__file__).resolve().parents[2]
BIN=ROOT/"os-image/config/rootfs-overlay/usr/local/bin"
def load(name):
    spec=importlib.util.spec_from_loader(name,loader=None); mod=importlib.util.module_from_spec(spec)
    exec(compile((BIN/name).read_text(),name,"exec"),mod.__dict__); return mod
class Fase51(unittest.TestCase):

    def test_notificacoes(self):
        with tempfile.TemporaryDirectory() as td:
            os.environ["CAO_HOME"]=td; m=load("cao-notificacoes")
            m.enviar("Ola","mundo"); self.assertEqual(m.nao_lidas(),1)
            m.marcar_lidas(); self.assertEqual(m.nao_lidas(),0)
            m.main(["dnd","ligar"]); m.enviar("Silencio")
            self.assertEqual(m.nao_lidas(),0)
            del os.environ["CAO_HOME"]

    def test_shell_e_versao(self):
        s=(BIN/"cao-shell").read_text()
        self.assertIn("notificacoes",s); self.assertIn("cao-notificacoes",s)
        v=json.loads((ROOT/"os-image/VERSION.json").read_text())
        self.assertEqual((v["version"],v["build"]),("27.12.5", 74))
if __name__=="__main__": unittest.main()
