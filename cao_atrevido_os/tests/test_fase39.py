import json, os, pathlib, stat, subprocess, tempfile, unittest
BIN = pathlib.Path(__file__).resolve().parents[2] / "os-image/config/rootfs-overlay/usr/local/bin"

# Mapeamento FALSO de teste - nunca o dicionario real (confidencial,
# vive so no ficheiro local do dono, fora do repositorio).
FAKE = {"ola mundo": "xpto zzz", "ola": "xpto", "segredo": "qqq"}


class Fase39(unittest.TestCase):
    def run_cli(self, args, home):
        env = dict(os.environ, HOME=str(home))
        return subprocess.run(["python3", str(BIN / "cao-kapes")] + args,
                              capture_output=True, text=True, env=env)

    def home_owner(self, td):
        home = td / "home"; (home / ".config/cao").mkdir(parents=True)
        (home / ".config/cao/identity.json").write_text(
            json.dumps({"nick": "cao_atrevido"}))
        return home

    def test_so_dono_e_import_local(self):
        with tempfile.TemporaryDirectory() as td:
            td = pathlib.Path(td); home = td / "home"; home.mkdir()
            # sem identidade do dono: recusa tudo
            r = self.run_cli(["estado"], home)
            self.assertEqual(r.returncode, 1); self.assertIn("Recusado", r.stdout)
            home = self.home_owner(td)
            self.assertIn("Sem dicionario", self.run_cli(["estado"], home).stdout)
            src = td / "dict.json"; src.write_text(json.dumps(FAKE))
            r = self.run_cli(["importar", str(src)], home)
            self.assertIn("3 entradas", r.stdout)
            dest = home / ".config/cao/kapes.json"
            self.assertEqual(stat.S_IMODE(dest.stat().st_mode), 0o600)
            self.assertIn("3 entradas", self.run_cli(["estado"], home).stdout)

    def test_codificar_descodificar_aviso(self):
        with tempfile.TemporaryDirectory() as td:
            td = pathlib.Path(td); home = self.home_owner(td)
            src = td / "dict.json"; src.write_text(json.dumps(FAKE))
            self.run_cli(["importar", str(src)], home)
            r = self.run_cli(["codificar", "Ola mundo, segredo!"], home)
            self.assertEqual(r.stdout.strip(), "Xpto zzz, qqq!")
            r = self.run_cli(["descodificar", "xpto zzz qqq"], home)
            self.assertEqual(r.stdout.strip(), "ola mundo segredo")
            r = self.run_cli(["aviso", "segredo ola"], home)
            self.assertEqual(r.stdout.strip(), "qqq xpto")
            avisos = (home / ".local/share/cao/kapes-avisos.json").read_text()
            self.assertNotIn("segredo", avisos)  # so codigo guardado
            self.assertIn("qqq xpto", self.run_cli(["avisos"], home).stdout)
            self.run_cli(["apagar"], home)
            self.assertIn("Sem dicionario", self.run_cli(["estado"], home).stdout)

    def test_codigo_publico_sem_dicionario(self):
        code = (BIN / "cao-kapes").read_text()
        # mecanismo le ficheiro local; nenhum mapeamento embutido
        self.assertIn("kapes.json", code)
        self.assertIn("importar", code)


if __name__ == "__main__":
    unittest.main()
