import pathlib, unittest
BIN=pathlib.Path(__file__).resolve().parents[2]/"os-image/config/rootfs-overlay/usr/local/bin"
class Fase34(unittest.TestCase):
    def test_clis(self):
        for n in ("cao-agenda","cao-meteo","cao-busca","cao-musica-plus"):
            self.assertTrue((BIN/n).exists(),n)
    def test_shell(self):
        s=(BIN/"cao-shell").read_text(); self.assertIn("app_agenda",s); self.assertIn("Agenda e meteo",s)
if __name__=="__main__": unittest.main()
