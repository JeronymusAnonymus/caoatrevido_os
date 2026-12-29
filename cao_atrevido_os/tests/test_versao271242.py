import importlib.util
import json
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BIN = ROOT / "os-image/config/rootfs-overlay/usr/local/bin"


def load(name):
    spec = importlib.util.spec_from_loader(name, loader=None)
    mod = importlib.util.module_from_spec(spec)
    exec(compile((BIN / name).read_text(), name, "exec"), mod.__dict__)
    return mod


class Test271242(unittest.TestCase):
    def test_boot_logos_sazonais(self):
        m = load("cao-bootlogo")
        self.assertEqual(m.variant_for(12, 25, 2026)[0], "christmas")
        self.assertEqual(m.variant_for(10, 31, 2026)[0], "halloween")
        self.assertEqual(m.variant_for(12, 31, 2026),
                         ("new-year", "Feliz Ano Novo 2027"))
        self.assertEqual(m.variant_for(1, 1, 2027),
                         ("new-year", "Feliz Ano Novo 2027"))
        self.assertEqual(m.variant_for(11, 27, 2026)[0], "c-a-birthday")
        self.assertEqual(m.variant_for(4, 1, 2027), ("mystery", "???"))
        self.assertIsNone(m.variant_for(6, 15, 2027))

    def test_gerar_variante_real(self):
        m = load("cao-bootlogo")
        base = ROOT / "cao_atrevido_os/bootlogo.png"
        with tempfile.TemporaryDirectory() as td:
            dest = Path(td) / "bootlogo.png"
            v = m.generate(dest, base, ("christmas", "Feliz Natal"))
            self.assertEqual(v[0], "christmas")
            self.assertGreater(dest.stat().st_size, 1000)
            # sem variante copia o base tal e qual
            dest2 = Path(td) / "normal.png"
            self.assertIsNone(m.generate(dest2, base, ()))
            self.assertEqual(dest2.read_bytes(), base.read_bytes())

    def test_shell_pranks_e_ctrl_alt_del(self):
        s = (BIN / "cao-shell").read_text()
        for trecho in ("def boot_logo_variant", "def spotlight_prank",
                       "spotlight_prank_overlay", "DO NOT DO THAT",
                       "DEVICE LOCKED", "Buttons run from mouse",
                       "todas as cores a passar",
                       "<Control-Alt-Delete>", "def ctrl_alt_del",
                       "Forçar paragem", "C-A Apps + Debian Store",
                       "Atualização disponível",
                       "Descarregar e atualizar", "Avançado"):
            self.assertIn(trecho, s)
        # prank nunca apaga/bloqueia a serio: so overlay com Esc
        self.assertIn("nada foi apagado nem bloqueado", s)

    def test_update_gera_bootlogo_sazonal(self):
        s = (BIN / "cao-update").read_text()
        self.assertIn("cao-bootlogo", s)
        self.assertIn('"gerar"', s)

    def test_versao(self):
        v = json.loads((ROOT / "os-image/VERSION.json").read_text())
        self.assertEqual((v["version"], v["build"]), ("27.12.47", 116))
        u = json.loads((ROOT / "site/updates.json").read_text())
        self.assertEqual(u["atual"]["versao"], "27.12.47")


if __name__ == "__main__":
    unittest.main()
