import importlib.util, json, unittest
from pathlib import Path
R = Path(__file__).resolve().parents[2]
BIN = R/"os-image/config/rootfs-overlay/usr/local/bin"
class T(unittest.TestCase):
    def test_screensaver_bounce_dvd(self):
        spec = importlib.util.spec_from_loader("ss", loader=None)
        src = (BIN/"cao-screensaver").read_text()
        ns = {"__name__": "ss"}
        exec(compile(src.split("def run()")[0], "cao-screensaver", "exec"), ns)
        bounce = ns["bounce"]
        # bate na direita: inverte vx e fica dentro
        x,y,vx,vy,hit = bounce(790,100,4,3,800,600,100)
        self.assertTrue(hit); self.assertLess(vx,0); self.assertEqual(x,700)
        # bate no topo
        x,y,vx,vy,hit = bounce(100,2,4,-3,800,600,100)
        self.assertTrue(hit); self.assertGreater(vy,0)
        # meio: sem batida
        self.assertFalse(bounce(100,100,4,3,800,600,100)[4])
        self.assertIn("bootlogo.png", src)
        shell = (BIN/"cao-shell").read_text()
        self.assertIn("_screensaver_tick", shell)
        self.assertIn("cao-screensaver", shell)
    def test_versao_documentada(self):
        v = json.loads((R/"os-image/VERSION.json").read_text())
        self.assertEqual((v["version"],v["build"]),("27.12.24",93))
        self.assertIn("Screensaver Cao DVD",(R/"site/updates.json").read_text())
        self.assertIn("27.12.24",(R/"site/atualizacoes.html").read_text())
if __name__ == "__main__":
    unittest.main()
