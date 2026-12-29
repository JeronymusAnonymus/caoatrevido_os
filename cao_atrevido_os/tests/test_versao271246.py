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


class Test271246(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.sh = load("cao-shell")
        cls.src = (BIN / "cao-shell").read_text()
        cls.office = load("cao-office")
        cls.modo = load("cao-modo")

    def test_versao_e_documentacao(self):
        v = json.loads((ROOT / "os-image/VERSION.json").read_text())
        self.assertEqual((v["version"], v["build"]), ("27.12.46", 115))
        u = json.loads((ROOT / "site/updates.json").read_text())
        self.assertEqual(u["atual"], {"versao": "27.12.46", "build": 115})
        self.assertEqual(u["atualizacoes"][0]["versao"], "27.12.46")
        self.assertEqual(u["atualizacoes"][1]["versao"], "27.12.45")
        for rel in ("site/atualizacoes.html",
                    "os-image/config/rootfs-overlay/usr/share/cao/atualizacoes.html"):
            self.assertIn('id="versao-27.12.46"', (ROOT / rel).read_text())
        self.assertIn("27.12.46 · build 115",
                      (ROOT / "site/descarregar.html").read_text())

    def test_modo_windows_escolha(self):
        self.assertEqual(self.sh.desktop_mode({"desktop_mode": "windows"}),
                         "windows")
        self.assertEqual(self.sh.desktop_mode({}, simple=True), "facil")
        self.assertEqual(self.sh.desktop_mode({}, simple=False), "ca")
        self.assertEqual(self.sh.desktop_mode({"desktop_mode": "lixo"},
                                              simple=False), "ca")
        win = self.sh.easy_setup_choices("windows")
        self.assertEqual(win["desktop_mode"], "windows")
        self.assertFalse(win["simple_mode"])
        self.assertTrue(win["skip_game_step"])
        self.assertIn("Como o Windows (barra de tarefas", self.src)
        self.assertIn("Modo do ambiente", self.src)
        self.assertIn("⊞ Iniciar", self.src)
        self.assertIn("⌕ Pesquisar", self.src)

    def test_office_e_solitaire_mesmo_microsoft(self):
        # URLs oficiais Microsoft, nunca clones nem Wine.
        self.assertEqual(
            self.sh.MS_APPS["msword"][1],
            "https://www.microsoft365.com/launch/word")
        self.assertEqual(
            self.sh.MS_APPS["msexcel"][1],
            "https://www.microsoft365.com/launch/excel")
        self.assertIn("microsoft365.com/launch/powerpoint",
                      self.sh.MS_APPS["mspowerpoint"][1])
        self.assertIn("outlook.office.com",
                      self.sh.MS_APPS["msoutlook"][1])
        self.assertEqual(self.sh.MS_APPS["solitaire"][1],
                         "https://zone.msn.com/")
        for app_id in ("msword", "msexcel", "mspowerpoint",
                       "msoutlook", "solitaire"):
            self.assertIn(app_id, self.sh.WINDOWS_TASKBAR)
            self.assertIn(f"def app_{app_id}", self.src)
        # cao-office concorda com a shell e abre em janela de app
        for app_id, (_nome, url) in self.sh.MS_APPS.items():
            self.assertEqual(self.office.app_url(app_id)[1], url)
        office_src = (BIN / "cao-office").read_text()
        self.assertIn("--app=", office_src)
        self.assertIn("cao-chromium", office_src)
        self.assertIsNone(self.office.app_url("word-clone"))

    def test_cao_modo_persiste(self):
        with tempfile.TemporaryDirectory() as td:
            home = Path(td)
            self.assertEqual(self.modo.current_mode(home), "ca")
            self.modo.set_mode("windows", home)
            self.assertEqual(self.modo.current_mode(home), "windows")
            cfg = json.loads(
                (home / ".config/cao-shell.json").read_text())
            self.assertEqual(cfg["desktop_mode"], "windows")
            self.modo.set_mode("facil", home)
            simples = json.loads(
                (home / ".config/cao/simples.json").read_text())
            self.assertTrue(simples["enabled"])
            self.modo.set_mode("ca", home)
            simples = json.loads(
                (home / ".config/cao/simples.json").read_text())
            self.assertFalse(simples["enabled"])

    def test_offline_na_iso(self):
        pkgs = (ROOT / "os-image/config/packages.txt").read_text()
        for pkg in ("libreoffice-writer", "libreoffice-calc",
                    "libreoffice-impress", "aisleriot",
                    "shim-signed", "grub-efi-amd64-signed"):
            self.assertIn("\n" + pkg + "\n", pkgs)


if __name__ == "__main__":
    unittest.main()
