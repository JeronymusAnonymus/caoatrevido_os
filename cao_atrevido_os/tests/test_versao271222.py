import json, unittest
from pathlib import Path
R = Path(__file__).resolve().parents[2]
LAUNCHER = (R/"os-image/config/rootfs-overlay/usr/local/bin/cao-launcher").read_text()
class T(unittest.TestCase):
    def test_launcher_nativo_sem_html(self):
        self.assertIn("native/gui.py", LAUNCHER)
        self.assertNotIn("47615", LAUNCHER)
        self.assertNotIn("--app=", LAUNCHER)
        self.assertNotIn("native/ui.ts", LAUNCHER)
    def test_versao_documentada(self):
        v = json.loads((R/"os-image/VERSION.json").read_text())
        self.assertGreaterEqual(v["build"], 91)
        self.assertIn("27.12.22", (R/"site/atualizacoes.html").read_text())
        self.assertIn("sem HTML", (R/"site/updates.json").read_text())
if __name__ == "__main__":
    unittest.main()
