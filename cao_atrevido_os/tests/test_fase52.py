import importlib.util,json,os,pathlib,tempfile,unittest
ROOT=pathlib.Path(__file__).resolve().parents[2]
BIN=ROOT/"os-image/config/rootfs-overlay/usr/local/bin"
def load(name):
    spec=importlib.util.spec_from_loader(name,loader=None); mod=importlib.util.module_from_spec(spec)
    exec(compile((BIN/name).read_text(),name,"exec"),mod.__dict__); return mod
class Fase52(unittest.TestCase):
    def test_energia(self):
        with tempfile.TemporaryDirectory() as td:
            base=pathlib.Path(td)
            (base/"class/power_supply/BAT0").mkdir(parents=True)
            (base/"class/power_supply/BAT0/capacity").write_text("87")
            (base/"class/power_supply/BAT0/status").write_text("Discharging")
            (base/"class/thermal/thermal_zone0").mkdir(parents=True)
            (base/"class/thermal/thermal_zone0/temp").write_text("45000")
            os.environ["CAO_SYS"]=td; m=load("cao-energia")
            self.assertEqual(m.bateria()[0]["percentagem"],"87")
            self.assertEqual(m.temperaturas()[0][1],45.0)
            self.assertEqual(m.perfil("poupanca")[0],"powersave")
            del os.environ["CAO_SYS"]
    def test_shell_e_versao(self):
        s=(BIN/"cao-shell").read_text()
        self.assertIn("energia",s); self.assertIn("cao-energia",s)
        v=json.loads((ROOT/"os-image/VERSION.json").read_text())
        self.assertEqual((v["version"],v["build"]),("27.12.5", 74))
if __name__=="__main__": unittest.main()
