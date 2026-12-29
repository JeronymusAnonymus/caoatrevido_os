import importlib.util
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BIN = ROOT / "os-image/config/rootfs-overlay/usr/local/bin"


def load(name):
    spec = importlib.util.spec_from_loader(name, loader=None)
    mod = importlib.util.module_from_spec(spec)
    exec(compile((BIN / name).read_text(), name, "exec"), mod.__dict__)
    return mod


class TestModoFacil(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.sh = load("cao-shell")
        cls.src = (BIN / "cao-shell").read_text()

    def test_dock_maior_no_modo_facil(self):
        normal = self.sh.dock_layout(1280, 8)
        facil = self.sh.dock_layout(1280, 8, simple=True)
        self.assertGreater(facil["icon"], normal["icon"])
        self.assertGreater(facil["cell"], normal["cell"])
        self.assertGreater(facil["label_font"], normal["label_font"])
        # continua a caber no ecra
        self.assertLessEqual(facil["width"], 1280 - 48 + 52)

    def test_inicio_facil_botoes_simples(self):
        ids = [a for a, _g, _l, _d in self.sh.EASY_HOME]
        self.assertEqual(ids[0], "chrome")
        for esperado in ("mensagens", "imagem", "ficheiros", "ajuda"):
            self.assertIn(esperado, ids)
        # todos os botoes sao apps do modo simples
        for app_id in ids:
            self.assertIn(app_id, self.sh.SIMPLE_APPS)
        self.assertEqual(self.sh.SIMPLE_APPS[0], "iniciofacil")
        self.assertIn("iniciofacil", self.sh.PARENTAL_ALWAYS)
        self.assertIn("def app_iniciofacil", self.src)
        self.assertIn('"Início Fácil"', self.src)

    def test_ajuda_guiada_passos_curtos(self):
        self.assertGreaterEqual(len(self.sh.EASY_TASKS), 6)
        for titulo, passos, app, btn in self.sh.EASY_TASKS:
            self.assertTrue(titulo)
            self.assertGreaterEqual(len(passos), 3)
            for passo in passos:
                self.assertLessEqual(len(passo), 90)
            if app:
                self.assertTrue(btn)

    def test_primeiro_arranque_facil(self):
        facil = self.sh.easy_setup_choices("facil")
        self.assertTrue(facil["simple_mode"])
        self.assertTrue(facil["large_text"])
        self.assertTrue(facil["skip_game_step"])
        self.assertTrue(facil["open_easy_home"])
        normal = self.sh.easy_setup_choices("normal")
        self.assertFalse(normal["simple_mode"])
        self.assertFalse(normal["skip_game_step"])
        # a pergunta existe e o facil salta o jogo
        self.assertIn("Muito simples (Modo Fácil", self.src)
        self.assertIn('state["game"] = "nenhum"', self.src)

    def test_sem_terminal_no_modo_facil(self):
        self.assertNotIn("terminal", self.sh.SIMPLE_APPS)


if __name__ == "__main__":
    unittest.main()
