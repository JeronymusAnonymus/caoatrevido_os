import json, unittest
from pathlib import Path
R = Path(__file__).resolve().parents[2]
class T(unittest.TestCase):
    def test_picom_compositor(self):
        self.assertIn("\npicom\n", (R/"os-image/config/packages.txt").read_text())
        x = (R/"os-image/config/rootfs-overlay/home/cao/.xinitrc").read_text()
        self.assertIn("picom --backend xrender", x)
        self.assertIn('"picom"', (R/"os-image/config/rootfs-overlay/usr/local/bin/cao-update").read_text())
    def test_dock_canto_rato_sem_f11(self):
        src = (R/"os-image/config/rootfs-overlay/usr/local/bin/cao-shell").read_text()
        self.assertIn("def dock_hot_corner", src)
        self.assertIn("_dock_hot_corner_tick", src)
        self.assertIn("winfo_pointerxy", src)
        ns = {}
        start = src.index("def dock_hot_corner")
        exec(src[start:src.index("\n\n", start)], ns)
        f = ns["dock_hot_corner"]
        self.assertTrue(f(2, 1078, 1920, 1080))      # canto inferior esquerdo
        self.assertTrue(f(1918, 1078, 1920, 1080))   # canto inferior direito
        self.assertFalse(f(960, 1078, 1920, 1080))   # meio em baixo nao
        self.assertFalse(f(2, 500, 1920, 1080))      # lado a meio nao
    def test_versao_documentada(self):
        v = json.loads((R/"os-image/VERSION.json").read_text())
        self.assertEqual((v["version"], v["build"]), ("27.12.28", 97))
        self.assertIn("Liquid Glass transparente", (R/"site/updates.json").read_text())
        self.assertIn("27.12.28", (R/"site/atualizacoes.html").read_text())
        self.assertIn("27.12.28", (R/"site/descarregar.html").read_text())
if __name__ == "__main__":
    unittest.main()
