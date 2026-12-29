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


class Test271247(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.sh = load("cao-shell")
        cls.src = (BIN / "cao-shell").read_text()
        cls.qvet = load("cao-qvet")

    def test_versao_e_documentacao(self):
        v = json.loads((ROOT / "os-image/VERSION.json").read_text())
        self.assertEqual((v["version"], v["build"]), ("27.12.47", 116))
        self.assertIn("QVET", v["description"])
        u = json.loads((ROOT / "site/updates.json").read_text())
        self.assertEqual(u["atual"], {"versao": "27.12.47", "build": 116})
        self.assertEqual(u["atualizacoes"][0]["versao"], "27.12.47")
        self.assertEqual(u["atualizacoes"][1]["versao"], "27.12.46")
        for rel in ("site/atualizacoes.html",
                    "os-image/config/rootfs-overlay/usr/share/cao/atualizacoes.html"):
            self.assertIn('id="versao-27.12.47"', (ROOT / rel).read_text())
        self.assertIn("27.12.47 · build 116",
                      (ROOT / "site/descarregar.html").read_text())

    def test_qvet_fixado_modo_windows(self):
        # App QVET Clinica na barra de tarefas + desktop do
        # Modo Como o Windows, ao lado de Office/Solitaire.
        self.assertIn("qvet", self.sh.WINDOWS_TASKBAR)
        self.assertIn("qvet", self.sh.WINDOWS_DESKTOP_ICONS)
        for app_id in ("msword", "msexcel", "solitaire"):
            self.assertIn(app_id, self.sh.WINDOWS_TASKBAR)
        self.assertIn('"qvet"', self.src)
        self.assertIn("QVET Clínica", self.src)
        self.assertIn("def app_qvet", self.src)
        self.assertIn('"cao-qvet", "abrir"', self.src)
        self.assertEqual(self.sh.QVET_URL, "https://go.qvet.net/")
        self.assertEqual(self.qvet.DEFAULT_URL, self.sh.QVET_URL)

    def test_qvet_url_so_oficial(self):
        ok = self.qvet.valid_qvet_url
        self.assertTrue(ok("https://go.qvet.net/"))
        self.assertTrue(ok("https://clinica.qvet.net/login"))
        self.assertFalse(ok("http://go.qvet.net/"))
        self.assertFalse(ok("https://qvet.net.evil.example/"))
        self.assertFalse(ok("https://evilqvet.net/"))
        self.assertFalse(ok("https://user:pass@go.qvet.net/"))
        self.assertFalse(ok("javascript:alert(1)"))
        self.assertFalse(ok(""))

    def test_qvet_endereco_clinica_persiste(self):
        with tempfile.TemporaryDirectory() as td:
            home = Path(td)
            self.assertEqual(self.qvet.clinic_url(home),
                             "https://go.qvet.net/")
            self.assertIsNone(
                self.qvet.set_clinic_url("https://evil.example", home))
            self.assertEqual(self.qvet.clinic_url(home),
                             "https://go.qvet.net/")
            self.assertEqual(
                self.qvet.set_clinic_url(
                    "https://clinica.qvet.net/", home),
                "https://clinica.qvet.net/")
            self.assertEqual(self.qvet.clinic_url(home),
                             "https://clinica.qvet.net/")
            self.assertEqual(
                self.qvet.set_clinic_url("predefinido", home),
                "https://go.qvet.net/")
            self.assertEqual(self.qvet.clinic_url(home),
                             "https://go.qvet.net/")

    def test_qvet_sem_password_guardada(self):
        src = (BIN / "cao-qvet").read_text()
        self.assertIn("--app=", src)
        self.assertIn("cao-chromium", src)
        self.assertNotIn("password", src.lower().replace(
            "palavra-passe", "").replace("u.password", ""))


if __name__ == "__main__":
    unittest.main()
