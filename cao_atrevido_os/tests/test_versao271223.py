import json, unittest
from pathlib import Path
R = Path(__file__).resolve().parents[2]
class T(unittest.TestCase):
    def test_apt_repo(self):
        build = (R/"apt-src/build-apt-repo.sh").read_text()
        self.assertIn("ca-launcher", build); self.assertIn("apt-ftparchive", build)
        self.assertIn("trusted=yes", (R/"site/apt/index.html").read_text())
        self.assertIn("apt install ca-launcher", (R/"site/descarregar.html").read_text())
        wrap = (R/"apt-src/ca-launcher").read_text()
        self.assertIn("SHASUMS256", wrap); self.assertNotIn("47615", wrap)
    def test_versao_documentada(self):
        v = json.loads((R/"os-image/VERSION.json").read_text())
        self.assertGreaterEqual(v["build"], 92)
        self.assertIn("27.12.23", (R/"site/atualizacoes.html").read_text())
        self.assertIn("Repositorio APT", (R/"site/updates.json").read_text())
if __name__ == "__main__":
    unittest.main()
