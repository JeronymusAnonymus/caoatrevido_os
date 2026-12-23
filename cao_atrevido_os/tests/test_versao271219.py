import json, unittest
from pathlib import Path
R = Path(__file__).resolve().parents[2]

class T(unittest.TestCase):
    def test_wiki_troubleshooting(self):
        payload = json.loads((R / "site/wiki.json").read_text())
        pages = {p["id"]: p for p in payload["pages"]}
        for pid in ("arranque-problemas", "bootlogo-preso", "recovery-mode",
                    "desbloquear-disco", "ecra-preto-arranque",
                    "letras-estranhas-arranque", "atualizar-recovery",
                    "desktop-janelas"):
            self.assertIn(pid, pages)
            self.assertEqual(pages[pid]["kind"], "guia")
            self.assertTrue(pages[pid]["tags"])
        blob = json.dumps([pages[p] for p in pages if "arranque" in p or
                           p in ("bootlogo-preso", "recovery-mode", "desbloquear-disco",
                                 "atualizar-recovery", "desktop-janelas")],
                          ensure_ascii=False)
        for banned in ("OptiPlex", "Dell"):
            self.assertNotIn(banned, blob)
        self.assertIn("Advanced options", pages["recovery-mode"]["body"])
        self.assertIn("Enter", pages["desbloquear-disco"]["body"])
        self.assertIn("sudo cao-update aplicar", pages["atualizar-recovery"]["body"])
        self.assertIn("Alt+Tab", pages["desktop-janelas"]["body"])
        v = json.loads((R / "os-image/VERSION.json").read_text())
        self.assertGreaterEqual(v["build"], 88)
        self.assertIn("27.12.19", (R / "site/atualizacoes.html").read_text())

if __name__ == "__main__":
    unittest.main()
