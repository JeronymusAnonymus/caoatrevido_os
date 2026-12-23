import json, unittest
from pathlib import Path
R=Path(__file__).resolve().parents[2]
SHELL=(R/"os-image/config/rootfs-overlay/usr/local/bin/cao-shell").read_text()
class T(unittest.TestCase):
    def test_canvas_lift(self):
        self.assertNotIn("dock_cv.lift()",SHELL)
        self.assertNotIn("cv.lift()",SHELL)
        self.assertIn("tk.Misc.lift(dock_cv)",SHELL)
    def test_window_isolated(self):
        self.assertIn("window() isolado", (R/"os-image/VERSION.json").read_text())
        v=json.loads((R/"os-image/VERSION.json").read_text())
        self.assertGreaterEqual(v["build"],90)
        self.assertIn("27.12.21",(R/"site/atualizacoes.html").read_text())
if __name__=="__main__": unittest.main()
