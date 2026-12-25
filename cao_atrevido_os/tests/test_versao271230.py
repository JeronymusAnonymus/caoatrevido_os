import json, unittest
from pathlib import Path
R = Path(__file__).resolve().parents[2]
SHELL = R / "os-image/config/rootfs-overlay/usr/local/bin/cao-shell"

class T(unittest.TestCase):
    def test_guardar_pass_visivel_empilhado(self):
        src = SHELL.read_text()
        i = src.index("def lock_password_card")
        block = src[i:src.index("\n        def base_name", i)]
        # campo e botao empilhados num frame proprio a direita,
        # nao lado a lado espremidos (bug reportado pelo Miguel)
        self.assertIn('right = tk.Frame(frame, bg=GLASS_CARD)', block)
        self.assertIn("entry = tk.Entry(right", block)
        self.assertIn('tk.Button(right, text="Guardar"', block)
        self.assertIn('entry.bind("<Return>"', block)
        self.assertNotIn('card_button(frame, "Guardar", save_lock', block)
        # continua a guardar so o hash, nunca a pass em claro
        self.assertIn('save_cfg("lock_hash", hashlib.sha256(', block)

    def test_versao_documentada(self):
        v = json.loads((R / "os-image/VERSION.json").read_text())
        self.assertGreaterEqual(tuple(map(int, v["version"].split("."))), (27, 12, 30))
        self.assertIn("27.12.30", (R / "site/updates.json").read_text())
        self.assertIn("27.12.30", (R / "site/atualizacoes.html").read_text())
        # badge do descarregar mostra a versao atual (pin na 27.12.31)
        self.assertIn("27.12.30", (R / "os-image/config/rootfs-overlay"
                     "/usr/share/cao/atualizacoes.html").read_text())

if __name__ == "__main__":
    unittest.main()
