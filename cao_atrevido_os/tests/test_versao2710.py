import importlib.util, importlib.machinery, json, os, pathlib, tempfile, unittest
R = pathlib.Path(__file__).resolve().parents[2]
BIN = R / "os-image/config/rootfs-overlay/usr/local/bin"
SHELL = (BIN / "cao-shell").read_text()

def load(name, env):
    for k, v in env.items():
        os.environ[k] = str(v)
    spec = importlib.util.spec_from_loader(
        name, importlib.machinery.SourceFileLoader(name, str(BIN / name)))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m

class V2710(unittest.TestCase):
    def test_versao_docs(self):
        v = json.loads((R / "os-image/VERSION.json").read_text())
        self.assertEqual((v["version"], v["build"]), ("27.11.3", 67))
        self.assertIn("208 línguas", (R/"site/atualizacoes.html").read_text())
        self.assertIn("Grátis nunca bloqueado", (R/"site/atualizacoes.html").read_text())
        d = json.loads((R / "site/updates.json").read_text())
        self.assertEqual(d["atual"], {"versao": "27.11.3", "build": 67})
        for f in ["site/atualizacoes.html",
                  "os-image/config/rootfs-overlay/usr/share/cao/atualizacoes.html"]:
            self.assertIn("Versão 27.10", (R / f).read_text())

    def test_catalogo_200_mais(self):
        cat = json.loads((R / "os-image/config/rootfs-overlay/usr/share/cao/idiomas.json").read_text())
        langs = cat["linguas"]
        self.assertGreaterEqual(len(langs), 200)
        self.assertGreaterEqual(sum(1 for l in langs if l["cobertura"] == "core"), 40)
        self.assertTrue(any(l["codigo"] == "ar" and l["rtl"] for l in langs))
        self.assertTrue(any(l["codigo"] == "he" and l["rtl"] for l in langs))
        codes = [l["codigo"] for l in langs]
        self.assertEqual(len(codes), len(set(codes)))

    def test_idiomas_core_e_fallback(self):
        with tempfile.TemporaryDirectory() as t:
            m = load("cao-idiomas", {
                "CAO_IDIOMA_CONFIG": pathlib.Path(t) / "idioma.json",
                "CAO_IDIOMAS_CATALOGO": R / "os-image/config/rootfs-overlay/usr/share/cao/idiomas.json"})
            self.assertEqual(len(m.CORE), 45)
            for code, table in m.CORE.items():
                self.assertEqual(len(table.split("|")), len(m.KEYS), code)
            self.assertEqual(m.translate("definicoes", "ja"), "設定")
            self.assertEqual(m.translate("ola", "ar"), "مرحبا")
            # parcial (sem core) cai para ingles, honesto
            parcial = next(l["codigo"] for l in m.catalog()
                           if l["cobertura"] == "parcial")
            self.assertEqual(m.translate("ola", parcial), "Hello")
            self.assertEqual(m.main(["x", "definir", "ar"]), 0)
            self.assertEqual(m.current(), "ar")
            self.assertEqual(m.main(["x", "definir", "xx"]), 1)

    def test_premium_niveis_e_gratis(self):
        with tempfile.TemporaryDirectory() as t:
            t = pathlib.Path(t)
            (t / "identity.json").write_text(json.dumps({"nick": "outro"}))
            (t / "conta.json").write_text(json.dumps({"nick": "outro", "ligacoes": 0}))
            m = load("cao-premium", {
                "CAO_CONTA_CONFIG": t / "conta.json",
                "CAO_IDENTITY_FILE": t / "identity.json",
                "CAO_SHELL_CONFIG": t / "shell.json"})
            self.assertEqual(m.tier(), "free")
            self.assertFalse(m.pode("cor_premium"))
            self.assertIn("idiomas", m.ESSENCIAL)
            (t / "conta.json").write_text(json.dumps({"ligacoes": 1}))
            self.assertEqual(m.tier(), "starter")
            self.assertTrue(m.pode("perfil"))
            self.assertFalse(m.pode("jogo_ppt"))
            (t / "conta.json").write_text(json.dumps({"ligacoes": 2}))
            self.assertEqual(m.tier(), "premium")
            self.assertTrue(m.pode("selo_estrela"))
            self.assertFalse(m.pode("autobuild"))
            (t / "identity.json").write_text(json.dumps({"nick": "cao_atrevido"}))
            self.assertEqual(m.tier(), "plus")
            self.assertTrue(m.pode("linha_admin"))
            self.assertEqual(m.main(["x", "aplicar"]), 0)
            cfg = json.loads((t / "shell.json").read_text())
            self.assertEqual(cfg["premium_badge"], "★ Plus")

    def test_shell_picker_e_premium(self):
        self.assertIn("200+ línguas", SHELL)
        self.assertIn("cao-idiomas", SHELL)
        self.assertIn("Premium no C_A OS", SHELL)
        self.assertIn("premium_badge", SHELL)
        up = (BIN / "cao-update").read_text()
        self.assertIn("usr/share/cao/idiomas.json", up)

if __name__ == "__main__":
    unittest.main()
