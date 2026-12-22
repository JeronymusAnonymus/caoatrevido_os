import importlib.util, importlib.machinery, json, os, pathlib, tempfile, unittest
R = pathlib.Path(__file__).resolve().parents[2]
BIN = R / "os-image/config/rootfs-overlay/usr/local/bin"
SHELL = (BIN / "cao-shell").read_text()

def load(env):
    for k, v in env.items():
        os.environ[k] = str(v)
    spec = importlib.util.spec_from_loader(
        "cao_shell_2711",
        importlib.machinery.SourceFileLoader("cao_shell_2711",
                                             str(BIN / "cao-shell")))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m

class V2711(unittest.TestCase):
    def test_versao_docs(self):
        v = json.loads((R / "os-image/VERSION.json").read_text())
        self.assertEqual((v["version"], v["build"]), ("27.11.3", 67))
        self.assertIn("~/Desktop", (R/"site/atualizacoes.html").read_text())
        self.assertIn("posição fica guardada", (R/"site/atualizacoes.html").read_text())
        d = json.loads((R / "site/updates.json").read_text())
        self.assertEqual(d["atual"], {"versao": "27.11.3", "build": 67})
        for f in ["site/atualizacoes.html",
                  "os-image/config/rootfs-overlay/usr/share/cao/atualizacoes.html"]:
            self.assertIn("Versão 27.11", (R / f).read_text())

    def test_desktop_crud_posicoes_lixo(self):
        with tempfile.TemporaryDirectory() as t:
            t = pathlib.Path(t)
            desk, pos = t / "Desktop", t / "pos.json"
            m = load({"CAO_DESKTOP_DIR": desk,
                      "CAO_DESKTOP_POSITIONS": pos})
            pasta = m.desktop_create(desk, "Projetos", True)
            nota = m.desktop_create(desk, "nota.txt", False)
            (desk / ".oculto").touch()
            self.assertEqual([e.name for e in m.desktop_entries()],
                             ["Projetos", "nota.txt"])
            with self.assertRaises(FileExistsError):
                m.desktop_create(desk, "nota.txt", False)
            with self.assertRaises(ValueError):
                m.desktop_create(desk, "../fuga", False)
            # posicao arrastada persiste (qualquer sitio)
            m.desktop_positions_save({"nota.txt": [640, 420]})
            self.assertEqual(m.desktop_positions_load()["nota.txt"],
                             [640, 420])
            # renomear mantem conteudo
            nota.write_text("ola")
            novo = m.desktop_rename(nota, "ideias.txt")
            self.assertEqual(novo.read_text(), "ola")
            # lixo recuperavel com trashinfo
            trashed = m.desktop_trash(novo, t / "Trash")
            self.assertTrue(trashed.exists())
            self.assertFalse(novo.exists())
            self.assertTrue((t / "Trash/info/ideias.txt.trashinfo").exists())

    def test_shell_ligacoes(self):
        for needle in ["_desktop_files", "Double-Button-1",
                       "B1-Motion", "desktop_positions_save",
                       "Nova pasta", "Novo ficheiro", "Renomear",
                       "Mover para o lixo", "Atualizar desktop"]:
            self.assertIn(needle, SHELL)
