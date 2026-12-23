import importlib.util, json, os, pathlib, tempfile, unittest
ROOT = pathlib.Path(__file__).resolve().parents[2]
BIN = ROOT / "os-image/config/rootfs-overlay/usr/local/bin"
def load(name):
    spec = importlib.util.spec_from_loader(name, loader=None)
    mod = importlib.util.module_from_spec(spec)
    exec(compile((BIN / name).read_text(), name, "exec"), mod.__dict__)
    return mod
class Fase47(unittest.TestCase):
    def test_20_coisas_e_dev(self):
        c = load("cao-centro")
        self.assertEqual(len(c.FEATURES), 21)  # 20 + dev
        nomes = [k for k,_ in c.FEATURES]
        for k in ("recuperacao","snapshots","loja","widgets","clipboard","captura","lan","backup","voz","gestos","areas","calendario","mail","browser","fps","minecraft","temas","delta","diagnostico","escola","dev"):
            self.assertIn(k, nomes)
    def test_dev_optin_snapshot_canal_rollback(self):
        with tempfile.TemporaryDirectory() as td:
            os.environ["CAO_CENTRO_HOME"] = td
            c = load("cao-centro")
            self.assertEqual(c.main(["x","dev","canal","dev"]), 2)  # sem dev mode
            self.assertEqual(c.main(["x","dev","ligar"]), 2)  # sem confirmar
            self.assertEqual(c.main(["x","dev","ligar","--confirmar"]), 0)
            self.assertEqual(c.main(["x","dev","canal","dev"]), 0)
            self.assertEqual(c.load()["update_channel"], "dev")
            self.assertEqual(c.main(["x","dev","rollback"]), 0)
            self.assertEqual(c.main(["x","dev","desligar"]), 0)
            self.assertEqual(c.load()["update_channel"], "stable")
            del os.environ["CAO_CENTRO_HOME"]
    def test_snapshot_escola_delta(self):
        with tempfile.TemporaryDirectory() as td:
            os.environ["CAO_CENTRO_HOME"] = td
            c = load("cao-centro")
            self.assertEqual(c.main(["x","snapshot","teste"]), 0)
            self.assertEqual(c.main(["x","restaurar","teste"]), 0)
            self.assertEqual(c.main(["x","escola","ligar","1234"]), 0)
            self.assertEqual(c.main(["x","escola","desligar","9999"]), 1)
            self.assertEqual(c.main(["x","escola","desligar","1234"]), 0)
            self.assertEqual(c.main(["x","delta"]), 0)
            del os.environ["CAO_CENTRO_HOME"]
    def test_conta_test_sem_credenciais(self):
        c = load("cao-centro")
        self.assertEqual(c.main(["x","dev","conta-test"]), 0)
        src = (BIN/"cao-centro").read_text().lower()
        self.assertIn("developer.test", src)
        self.assertNotIn("password=", src); self.assertNotIn("passwd", src)
    def test_shell_layout_e_versao(self):
        v = json.loads((ROOT/"os-image/VERSION.json").read_text())
        self.assertEqual((v["version"], v["build"]), ("27.12.5", 74))
        shell = (BIN/"cao-shell").read_text()
        self.assertIn("app_centro", shell); self.assertIn("_card47", shell)
        self.assertIn("wraplength=205", shell)
        upd = (BIN/"cao-update").read_text()
        self.assertIn("update_channel", upd); self.assertIn("heads/", upd)
