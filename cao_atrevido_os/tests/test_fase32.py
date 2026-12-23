import json, os, subprocess, sys, tempfile, unittest
from pathlib import Path
BIN = Path(__file__).resolve().parents[2] / "os-image/config/rootfs-overlay/usr/local/bin"
def run(name, args, env):
    e = dict(os.environ, **env)
    return subprocess.run([sys.executable, str(BIN / name)] + args,
                          capture_output=True, text=True, env=e)
class Fase32Test(unittest.TestCase):
    def test_tarefas(self):
        with tempfile.TemporaryDirectory() as d:
            env = {"CAO_TAREFAS_FILE": f"{d}/t.json"}
            self.assertIn("adicionada", run("cao-tarefas", ["adicionar", "X", "--prioridade", "alta", "--prazo", "2020-01-01"], env).stdout)
            self.assertIn("ATRASADA", run("cao-tarefas", ["listar"], env).stdout)
            self.assertIn("Concluida", run("cao-tarefas", ["concluir", "1"], env).stdout)
            self.assertIn("Abertas: 0", run("cao-tarefas", ["estatisticas"], env).stdout)
    def test_lembretes_e_saude(self):
        with tempfile.TemporaryDirectory() as d:
            env = {"CAO_LEMBRETES_FILE": f"{d}/l.json", "CAO_LEMBRETES_AGORA": "2026-12-18T14:00"}
            run("cao-lembretes", ["adicionar", "2026-12-18 13:00", "Publicar"], env)
            self.assertIn("Publicar", run("cao-lembretes", ["devidos"], env).stdout)
        self.assertIn("Disco:", run("cao-saude", ["estado"], {}).stdout)
    def test_version(self):
        v = json.loads((BIN.parents[4] / "VERSION.json").read_text())
        self.assertEqual((v["version"], v["build"]), ("27.12.5", 74))
if __name__ == "__main__":
    unittest.main()
