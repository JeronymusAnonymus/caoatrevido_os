import json, os, pathlib, subprocess, tempfile, unittest
R = pathlib.Path(__file__).resolve().parents[2]
BIN = R / "os-image/config/rootfs-overlay/usr/local/bin/cao-autobuild-papel"
SHELL = (R / "os-image/config/rootfs-overlay/usr/local/bin/cao-shell").read_text()

class V277(unittest.TestCase):
    def test_versao_e_docs(self):
        v = json.loads((R / "os-image/VERSION.json").read_text())
        self.assertEqual((v["version"], v["build"]), ("27.12.5", 74))
        self.assertIn("papel", (R/"site/atualizacoes.html").read_text())
        for f in ["site/atualizacoes.html",
                  "os-image/config/rootfs-overlay/usr/share/cao/atualizacoes.html"]:
            self.assertIn("Versão 27.7", (R / f).read_text())
        d = json.loads((R / "site/updates.json").read_text())
        self.assertEqual(d["atual"], {"versao": "27.12", "build": 69})
        self.assertEqual([a for a in d["atualizacoes"] if a.get("versao")=="27.7"][0]["versao"], "27.7")

    def test_shell_botoes_e_fecha(self):
        self.assertIn("Imprimir folha de autorização", SHELL)
        self.assertIn("Digitalizar folha marcada", SHELL)
        self.assertIn("cao-autobuild-papel", SHELL)

    def _env(self, tmp, nick="cao_atrevido"):
        ident = pathlib.Path(tmp) / "id.json"
        ident.write_text(json.dumps({"nick": nick}))
        return {**os.environ, "CAO_PAPEL_STATE": str(pathlib.Path(tmp) / "st"),
                "CAO_IDENTITY_FILE": str(ident)}

    def _run(self, env, *args):
        return subprocess.run(["python3", str(BIN), *args], env=env,
                              capture_output=True, text=True)

    def test_folha_marcada_e_uso_unico(self):
        from PIL import Image, ImageDraw
        with tempfile.TemporaryDirectory() as tmp:
            env = self._env(tmp)
            r = self._run(env, "pedir", "--titulo", "Teste papel",
                          "--descricao", "risco baixo")
            self.assertEqual(r.returncode, 0, r.stderr)
            folha = next((pathlib.Path(tmp) / "st").glob("folha-*.png"))
            self.assertTrue(list((pathlib.Path(tmp) / "st").glob("folha-*.pdf")))
            img = Image.open(folha); d = ImageDraw.Draw(img)
            W, H = img.size
            x0, y0, x1, y1 = .55 * W, .66 * H, .64 * W, .725 * H
            d.line([x0 + 8, y0 + 8, x1 - 8, y1 - 8], fill="black", width=10)
            d.line([x0 + 8, y1 - 8, x1 - 8, y0 + 8], fill="black", width=10)
            scan = Image.new("RGB", (1500, 2100), "white")
            scan.paste(img.resize((1350, 1910)), (70, 90))
            sp = pathlib.Path(tmp) / "scan.png"; scan.save(sp)
            r = self._run(env, "digitalizar", str(sp))
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertIn("REJEITAR", r.stdout)
            r2 = self._run(env, "digitalizar", str(sp))
            self.assertNotEqual(r2.returncode, 0)  # uso unico

    def test_sem_marca_e_nao_admin(self):
        with tempfile.TemporaryDirectory() as tmp:
            r = self._run(self._env(tmp, nick="outro"), "pedir",
                          "--titulo", "x")
            self.assertNotEqual(r.returncode, 0)
            env = self._env(tmp)
            self._run(env, "pedir", "--titulo", "x")
            folha = next((pathlib.Path(tmp) / "st").glob("folha-*.png"))
            r = self._run(env, "digitalizar", str(folha))
            self.assertNotEqual(r.returncode, 0)  # nenhuma caixa marcada

if __name__ == "__main__":
    unittest.main()
