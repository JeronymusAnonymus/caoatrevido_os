import importlib.util
import json
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OVERLAY = ROOT / "os-image/config/rootfs-overlay"
BIN = OVERLAY / "usr/local/bin"


def load(name):
    spec = importlib.util.spec_from_loader(
        name.replace("-", "_"), loader=None)
    mod = importlib.util.module_from_spec(spec)
    code = (BIN / name).read_text()
    exec(compile(code, name, "exec"), mod.__dict__)
    return mod


class Test271249(unittest.TestCase):
    def test_versao_e_documentacao(self):
        v = json.loads((ROOT / "os-image/VERSION.json").read_text())
        self.assertEqual((v["version"], v["build"]),
                         ("27.12.50", 119))
        self.assertIn("PixelCloud", v["description"])
        self.assertIn("~/PixelCloud", v["description"])
        u = json.loads((ROOT / "site/updates.json").read_text())
        self.assertEqual(u["atual"],
                         {"versao": "27.12.50", "build": 119})
        self.assertEqual(u["atualizacoes"][0]["versao"], "27.12.50")
        self.assertEqual(u["atualizacoes"][1]["versao"], "27.12.49")
        for rel in ("site/atualizacoes.html",
                    "os-image/config/rootfs-overlay/usr/share/cao/"
                    "atualizacoes.html"):
            self.assertIn('id="versao-27.12.49"',
                          (ROOT / rel).read_text())
        self.assertIn("27.12.50 · build 119",
                      (ROOT / "site/descarregar.html").read_text())

    def test_links_de_perfil_e_post(self):
        pg = load("cao-pixpixelgram")
        self.assertEqual(
            pg.profile_url("cao_atrevido"),
            "https://pixpixelgram.netlify.app/#/perfil/cao_atrevido")
        self.assertEqual(
            pg.profile_url("@misha.makes"),
            "https://pixpixelgram.netlify.app/#/perfil/misha.makes")
        self.assertEqual(
            pg.post_url("s1"),
            "https://pixpixelgram.netlify.app/#/post/s1")
        # Utilizadores falsos/perigosos recusados.
        for mau in ("", "a b", "../etc", "x" * 31, "a/b", None):
            self.assertIsNone(pg.profile_url(mau), mau)
        self.assertIsNone(pg.post_url("../../etc"))

    def test_app_na_shell_e_update(self):
        shell = (BIN / "cao-shell").read_text()
        self.assertIn('("pixpixelgram",', shell)
        self.assertIn('"Pixpixelgram"', shell)
        self.assertIn("def app_pixpixelgram", shell)
        self.assertIn('"cao-pixpixelgram", "abrir"', shell)
        desktop = (OVERLAY / "usr/share/applications/"
                   "cao-pixpixelgram.desktop").read_text()
        self.assertIn("Exec=cao-pixpixelgram abrir", desktop)
        update = (BIN / "cao-update").read_text()
        self.assertIn(
            "usr/share/applications/cao-pixpixelgram.desktop",
            update)

    def test_cli_estado_e_link(self):
        out = subprocess.run(
            [sys.executable, str(BIN / "cao-pixpixelgram"),
             "link", "cao_atrevido"],
            capture_output=True, text=True, timeout=20)
        self.assertEqual(out.returncode, 0)
        self.assertIn("#/perfil/cao_atrevido", out.stdout)
        out = subprocess.run(
            [sys.executable, str(BIN / "cao-pixpixelgram"),
             "estado"],
            capture_output=True, text=True, timeout=20)
        self.assertEqual(out.returncode, 0)
        self.assertIn("Pixpixelgram", out.stdout)


if __name__ == "__main__":
    unittest.main()
