import json, unittest
from pathlib import Path
R = Path(__file__).resolve().parents[2]
OV = R / "os-image/config/rootfs-overlay"

class T(unittest.TestCase):
    def test_seguro_sem_config_root(self):
        desk = (OV / "usr/local/bin/cao-desktop").read_text()
        # Xorg recusa -config a nao-root: seguro falhava sempre
        self.assertNotIn('-nolisten tcp -config', desk)
        self.assertIn("LIBGL_ALWAYS_SOFTWARE=1", desk)
        # nunca so seguro / uma so tentativa
        self.assertIn('ORDEM="seguro normal seguro"', desk)
        self.assertIn('ORDEM="normal seguro normal seguro"', desk)
        # espera Plymouth sair (DRM/VT) antes do startx
        self.assertIn("while plymouth_vivo", desk)  # 27.12.40: ping como user falha sempre
        # erro exato visivel no ecra de recuperacao
        self.assertIn("ultimas linhas do arranque grafico", desk)

    def test_xinitrc_cookie_velho(self):
        x = (OV / "home/cao/.xinitrc").read_text()
        self.assertIn("env -u XAUTHORITY xset q", x)
        self.assertIn("unset XAUTHORITY", x)

    def test_versao_documentada(self):
        v = json.loads((R / "os-image/VERSION.json").read_text())
        self.assertGreaterEqual(v["build"], 103)
        for rel in ("site/updates.json", "site/atualizacoes.html",
                    "os-image/config/rootfs-overlay/usr/share/cao/atualizacoes.html"):
            self.assertIn("27.12.34", (R / rel).read_text(), rel)
