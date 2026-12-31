"""27.12.59: modo dono cao-elevated documentado PT/EN."""
import json, unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
class Test271259(unittest.TestCase):
    def test_versao_e_docs(self):
        v = json.loads((ROOT / "os-image/VERSION.json").read_text())
        self.assertEqual((v["version"], v["build"]), ("27.12.59", 128))
        for key in ("description", "description_en"):
            self.assertIn("cao-elevated temporary C_A start build", v[key])
            self.assertIn("2FA", v[key])
        u = json.loads((ROOT / "site/updates.json").read_text())
        self.assertEqual(u["atual"], {"versao": "27.12.59", "build": 128})
        self.assertEqual(u["atualizacoes"][1]["versao"], "27.12.58")
        for rel in ("site/atualizacoes.html",
                    "os-image/config/rootfs-overlay/usr/share/cao/atualizacoes.html"):
            self.assertIn('id="versao-27.12.59"', (ROOT / rel).read_text(), rel)
    def test_comando_documentado(self):
        src = (ROOT / "os-image/config/rootfs-overlay/usr/local/bin/cao-elevated").read_text()
        self.assertIn('["temporary", "C_A", "start", "build"]', src)
        self.assertIn('["temporary", "C_A", "stop", "build"]', src)
if __name__ == "__main__":
    unittest.main()
