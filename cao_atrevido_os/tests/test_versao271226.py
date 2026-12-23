import importlib.machinery
import importlib.util, json, unittest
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
    def test_cao32_api_sem_tk_direto_nas_apps(self):
        cao32 = load("cao32")
        self.assertIn(cao32.info()["cao32"], ("0.1", "0.2"))
        for api in ("CaoWindow","label","button","canvas","run"):
            self.assertIn(api, cao32.info()["api"])
        bsod = (BIN/"cao-bsod").read_text()
        # BSOD usa Cao32, nao cria janelas Tk diretamente
        self.assertIn("CaoWindow", bsod)
        self.assertNotIn("tk.Tk(", bsod)
        self.assertIn(":(", bsod)  # Cao triste
        self.assertIn("CAO_DESKTOP_CRASH", bsod)
    def test_bsod_so_no_desktop(self):
        x = (R/"os-image/config/rootfs-overlay/home/cao/.xinitrc").read_text()
        self.assertIn("cao-bsod --rc", x)
        # terminal nao chama o BSOD
        shell = (BIN/"cao-shell").read_text()
        self.assertNotIn("cao-bsod", shell)
    def test_versao_documentada(self):
        v = json.loads((R/"os-image/VERSION.json").read_text())
        self.assertGreaterEqual(v["build"], 95)  # 27.12.26 documentada abaixo
        self.assertIn("Cao32",(R/"site/updates.json").read_text())
        self.assertIn("27.12.26",(R/"site/atualizacoes.html").read_text())
if __name__ == "__main__":
    unittest.main()
