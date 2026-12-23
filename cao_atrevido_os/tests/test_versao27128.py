import importlib.util, json, os, subprocess, tarfile, tempfile, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BIN = ROOT / "os-image/config/rootfs-overlay/usr/local/bin"


def load(name):
    spec = importlib.util.spec_from_loader(name, loader=None)
    mod = importlib.util.module_from_spec(spec)
    code = (BIN / name).read_text()
    exec(compile(code, name, "exec"), mod.__dict__)
    return mod


class Test27128(unittest.TestCase):
    def test_version_e_docs(self):
        v = json.loads((ROOT / "os-image/VERSION.json").read_text())
        self.assertEqual((v["version"], v["build"]), ("27.12.9", 78))
        self.assertIn("C_A Ponte", (ROOT / "site/updates.json").read_text())
        u = json.loads((ROOT / "site/updates.json").read_text())
        self.assertEqual(u["atual"], {"versao": "27.12.9", "build": 78})
        for rel in ("site/atualizacoes.html",
                    "os-image/config/rootfs-overlay/usr/share/cao/"
                    "atualizacoes.html"):
            self.assertIn('id="versao-27.12.8"', (ROOT / rel).read_text())
        self.assertIn("Versão 27.12.9 · build 78",
                      (ROOT / "site/descarregar.html").read_text())

    def test_screenshare_so_ver_e_janela(self):
        rem = load("cao-remoto")
        cmd = rem.comando_x11vnc("192.168.1.50", "/tmp/x.passwd",
                                 display=":0")
        self.assertIn("-viewonly", cmd)          # só ver por defeito
        self.assertNotIn("-id", cmd)
        cmd = rem.comando_x11vnc("192.168.1.50", "/tmp/x.passwd",
                                 display=":0", janela="0x03e00003")
        self.assertEqual(cmd[cmd.index("-id") + 1], "0x03e00003")
        self.assertIn("-viewonly", cmd)
        cmd = rem.comando_x11vnc("192.168.1.50", "/tmp/x.passwd",
                                 display=":0", controlo=True)
        self.assertNotIn("-viewonly", cmd)       # controlo explícito
        self.assertIn("popup:60", cmd)           # aprovação mantém-se

    def test_janelas_parse_e_validacao(self):
        rem = load("cao-remoto")
        texto = ("0x03e00003  0 optiplex Chromium\n"
                 "0x03e00007  0 optiplex Minecraft 1.21\n"
                 "0x00000001 -1 optiplex @!0,0;BDHF\n")
        janelas = rem.parse_wmctrl(texto)
        self.assertEqual([j["titulo"] for j in janelas],
                         ["Chromium", "Minecraft 1.21"])
        self.assertEqual(rem.validar_janela("0x03e00003"), "0x03e00003")
        self.assertIsNone(rem.validar_janela("0x03; rm -rf /"))
        self.assertIsNone(rem.validar_janela(""))

    def test_ponte_embala_e_abre_sem_segredos(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp) / "casa"
            (home / "Desktop").mkdir(parents=True)
            (home / "Desktop" / "trabalho.txt").write_text("ola ponte")
            cfg = home / ".config" / "cao"
            cfg.mkdir(parents=True)
            (cfg / "tema.json").write_text('{"tema": "vidro"}')
            (cfg / "kapes.json").write_text('{"segredo": "nunca"}')
            env = dict(os.environ, CAO_PONTE_HOME=str(home))
            pacote = Path(tmp) / "teste.caoponte"
            res = subprocess.run(
                ["python3", str(BIN / "cao-ponte"), "embalar",
                 "--saida", str(pacote)],
                capture_output=True, text=True, env=env)
            self.assertEqual(res.returncode, 0, res.stderr)
            with tarfile.open(pacote) as tar:
                nomes = tar.getnames()
            self.assertIn("dados/Desktop/trabalho.txt", nomes)
            self.assertIn("dados/definicoes/tema.json", nomes)
            self.assertFalse(any("kapes" in n for n in nomes),
                             "Kapês nunca viaja na Ponte")
            destino = Path(tmp) / "reposto"
            res = subprocess.run(
                ["python3", str(BIN / "cao-ponte"), "abrir",
                 str(pacote), "--destino", str(destino)],
                capture_output=True, text=True, env=env)
            self.assertEqual(res.returncode, 0, res.stderr)
            self.assertEqual(
                (destino / "Desktop" / "trabalho.txt").read_text(),
                "ola ponte")
            self.assertTrue((destino / "LEIA-ME.txt").exists())

    def test_ponte_recusa_pacote_adulterado(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp) / "casa"
            (home / "Desktop").mkdir(parents=True)
            (home / "Desktop" / "a.txt").write_text("original")
            env = dict(os.environ, CAO_PONTE_HOME=str(home))
            pacote = Path(tmp) / "ok.caoponte"
            subprocess.run(["python3", str(BIN / "cao-ponte"),
                            "embalar", "--saida", str(pacote)],
                           capture_output=True, env=env, check=True)
            # Adulterar o conteúdo mantendo o manifesto.
            mau = Path(tmp) / "mau.caoponte"
            with tarfile.open(pacote) as tar:
                membros = {m.name: tar.extractfile(m).read()
                           for m in tar.getmembers() if m.isfile()}
            membros["dados/Desktop/a.txt"] = b"adulterado"
            import io
            with tarfile.open(mau, "w:gz") as tar:
                for nome, dados in membros.items():
                    info = tarfile.TarInfo(nome)
                    info.size = len(dados)
                    tar.addfile(info, io.BytesIO(dados))
            destino = Path(tmp) / "nao-deve-existir"
            res = subprocess.run(
                ["python3", str(BIN / "cao-ponte"), "abrir",
                 str(mau), "--destino", str(destino)],
                capture_output=True, text=True, env=env)
            self.assertEqual(res.returncode, 1)
            self.assertFalse(destino.exists())

    def test_shell_launchpad_ecra_e_ponte(self):
        s = (BIN / "cao-shell").read_text()
        self.assertIn('("ecra", "📺", "Partilhar ecrã")', s)
        self.assertIn('("ponte", "🌉", "C_A Ponte")', s)
        self.assertIn("def app_ecra(self)", s)
        self.assertIn("def app_ponte(self)", s)
        self.assertIn('"--janela"', s)


if __name__ == "__main__":
    unittest.main()
