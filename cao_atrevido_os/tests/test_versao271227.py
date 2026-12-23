import importlib.machinery
import importlib.util, json, os, subprocess, sys, unittest
from pathlib import Path
R = Path(__file__).resolve().parents[2]
BIN = R/"os-image/config/rootfs-overlay/usr/local/bin"
def load(name):
    spec = importlib.util.spec_from_file_location(
        name, BIN/name,
        loader=importlib.machinery.SourceFileLoader(name, str(BIN/name)))
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    return m
class T(unittest.TestCase):
    def test_cao32_e_bsod_sem_tk(self):
        for name in ("cao32", "cao-bsod"):
            src = (BIN/name).read_text()
            self.assertNotIn("import tkinter", src, name)
            self.assertNotIn("tk.Tk(", src, name)
            self.assertNotIn("PhotoImage", src, name)
        cao32 = load("cao32")
        self.assertEqual(cao32.info()["cao32"], "0.2")
        self.assertIn("X11", cao32.info()["backend"])
        self.assertIn("sem Tk", cao32.info()["backend"])
    def test_sem_x11_nao_fica_pendurado(self):
        env = dict(os.environ, DISPLAY="")
        r = subprocess.run([sys.executable, str(BIN/"cao-bsod"),
                            "--rc", "1", "--segundos", "30"],
                           capture_output=True, text=True, timeout=10, env=env)
        # sai logo para o terminal (3), nao espera os 30s
        self.assertEqual(r.returncode, 3)
        self.assertIn("sem X11", r.stderr)
    def test_versao_documentada(self):
        v = json.loads((R/"os-image/VERSION.json").read_text())
        self.assertGreaterEqual(v["build"], 96)  # 27.12.27 foi build 96
        self.assertIn("sem Tk", (R/"site/updates.json").read_text())
        self.assertIn("27.12.27", (R/"site/atualizacoes.html").read_text())
        self.assertIn("build", (R/"site/descarregar.html").read_text())  # badge avanca com versoes novas
if __name__ == "__main__":
    unittest.main()
