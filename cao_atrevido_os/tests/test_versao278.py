import json, os, pathlib, subprocess, tempfile, unittest
R = pathlib.Path(__file__).resolve().parents[2]
BIN = R / "os-image/config/rootfs-overlay/usr/local/bin/cao-autobuild-papel"
SHELL = (R / "os-image/config/rootfs-overlay/usr/local/bin/cao-shell").read_text()
AB = (R / "os-image/config/rootfs-overlay/usr/local/bin/cao-autobuild").read_text()

class V278(unittest.TestCase):
    def test_versao_docs(self):
        v = json.loads((R / "os-image/VERSION.json").read_text())
        self.assertEqual((v["version"], v["build"]), ("27.11.3", 67))
        self.assertIn("só para o Miguel", (R/"site/atualizacoes.html").read_text())
        self.assertIn("Qualquer computador com C_A OS pode digitalizar",
                      (R/"site/atualizacoes.html").read_text())
        d = json.loads((R / "site/updates.json").read_text())
        self.assertEqual(d["atual"], {"versao": "27.11.3", "build": 67})
        for f in ["site/atualizacoes.html",
                  "os-image/config/rootfs-overlay/usr/share/cao/atualizacoes.html"]:
            self.assertIn("Versão 27.8", (R / f).read_text())

    def test_sem_bypass_e_escondido(self):
        self.assertNotIn('cfg.get("admin_only") is False', SHELL)
        self.assertNotIn('if not cfg.get("admin_only"', AB)
        # entradas geradas so para admin
        self.assertIn("if is_admin():\n        toggles.append", SHELL)
        self.assertIn('if app_id == "autobuild" and not is_admin():', SHELL)

    def _env(self, tmp, nick):
        ident = pathlib.Path(tmp) / f"id-{nick}.json"
        ident.write_text(json.dumps({"nick": nick}))
        return {**os.environ, "CAO_PAPEL_STATE": str(pathlib.Path(tmp) / "st"),
                "CAO_IDENTITY_FILE": str(ident)}

    def _run(self, env, *args):
        return subprocess.run(["python3", str(BIN), *args], env=env,
                              capture_output=True, text=True)

    def test_imprimir_so_miguel_digitalizar_qualquer(self):
        from PIL import Image, ImageDraw
        with tempfile.TemporaryDirectory() as tmp:
            outro = self._env(tmp, "outro")
            miguel = self._env(tmp, "cao_atrevido")
            # imprimir/pedir e estado: so Miguel
            self.assertNotEqual(self._run(
                outro, "pedir", "--titulo", "x").returncode, 0)
            self.assertNotEqual(self._run(outro, "estado").returncode, 0)
            r = self._run(miguel, "pedir", "--titulo", "Teste 27.8")
            self.assertEqual(r.returncode, 0, r.stderr)
            folha = next((pathlib.Path(tmp) / "st").glob("folha-*.png"))
            img = Image.open(folha); d = ImageDraw.Draw(img)
            W, H = img.size
            x0, y0, x1, y1 = .10 * W, .66 * H, .19 * W, .725 * H
            d.line([x0+8, y0+8, x1-8, y1-8], fill="black", width=10)
            d.line([x0+8, y1-8, x1-8, y0+8], fill="black", width=10)
            scan = pathlib.Path(tmp) / "scan.png"; img.save(scan)
            # qualquer C_A OS le; nao consome nem aplica
            r = self._run(outro, "ler", str(scan))
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertIn("APROVAR", r.stdout)
            self.assertIn("nada foi aplicado", r.stdout)
            r = self._run(outro, "digitalizar", str(scan))
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertIn("nada foi aplicado", r.stdout)
            # codigo do Miguel ainda valido: ele aplica, uso unico
            r = self._run(miguel, "digitalizar", str(scan))
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertIn("APROVAR", r.stdout)
            self.assertNotEqual(self._run(
                miguel, "digitalizar", str(scan)).returncode, 0)

if __name__ == "__main__":
    unittest.main()

class V278Sync(unittest.TestCase):
    def test_uma_folha_por_proposta_entre_pcs(self):
        with tempfile.TemporaryDirectory() as tmp:
            sync = str(pathlib.Path(tmp) / "sync")
            def env(pc):
                ident = pathlib.Path(tmp) / f"id-{pc}.json"
                ident.write_text(json.dumps({"nick": "cao_atrevido"}))
                return {**os.environ,
                        "CAO_PAPEL_STATE": str(pathlib.Path(tmp) / pc),
                        "CAO_IDENTITY_FILE": str(ident),
                        "CAO_PAPEL_SYNC_DIR": sync}
            def run(e, *a):
                return subprocess.run(["python3", str(BIN), *a], env=e,
                                      capture_output=True, text=True)
            r1 = run(env("pc1"), "pedir", "--titulo", "P",
                     "--proposta", "prop-1")
            self.assertEqual(r1.returncode, 0, r1.stderr)
            r2 = run(env("pc2"), "pedir", "--titulo", "P",
                     "--proposta", "prop-1")
            self.assertEqual(r2.returncode, 0, r2.stderr)
            self.assertIn("Já impressa", r2.stdout)
            self.assertFalse(list((pathlib.Path(tmp) / "pc2").glob("folha-*.pdf")))
            r3 = run(env("pc2"), "pedir", "--titulo", "Q",
                     "--proposta", "prop-2")
            self.assertIn("Folha pronta", r3.stdout)
            r4 = run(env("pc2"), "pedir", "--titulo", "P",
                     "--proposta", "prop-1", "--reimprimir")
            self.assertIn("Folha pronta", r4.stdout)
