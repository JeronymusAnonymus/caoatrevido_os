import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OVERLAY = ROOT / "os-image/config/rootfs-overlay"
BIN = OVERLAY / "usr/local/bin"


def load(name):
    spec = importlib.util.spec_from_loader(
        name.replace("-", "_"), loader=None)
    mod = importlib.util.module_from_spec(spec)
    code = (BIN / name).read_text()
    exec(compile(code, name, "exec"), mod.__dict__)
    return mod


def load_shell_helpers():
    """Executa so os helpers puros da shell (sem Tk)."""
    src = (BIN / "cao-shell").read_text()
    ns = {"Path": Path}
    import os
    import shutil
    import time
    ns.update(os=os, shutil=shutil, time=time,
              HOME=Path(tempfile.mkdtemp()))
    for start_marker, end_marker in (
            ("def dock_layout", "\ndef dock_short_label"),
            ("def dock_groups", "\n\n# 27.12.20"),
            ("def desktop_trash", "\n\n# Fase 37"),
            ("def trash_count", "\n# ---------- janelas externas")):
        start = src.index(start_marker)
        end = src.index(end_marker, start)
        exec(compile(src[start:end], "cao-shell", "exec"), ns)
    # ESSENTIAL_DOCK literal
    start = src.index("ESSENTIAL_DOCK = [")
    end = src.index("]\n", start) + 1
    exec(compile(src[start:end], "cao-shell", "exec"), ns)
    return ns


class Test271250(unittest.TestCase):
    def test_versao_e_documentacao(self):
        v = json.loads((ROOT / "os-image/VERSION.json").read_text())
        self.assertEqual((v["version"], v["build"]),
                         ("27.12.52", 121))
        for needle in ("PixelCloud", "categorias", "Ecossistema",
                       "Gratis", "27.12.45"):
            self.assertIn(needle, v["description"])
        u = json.loads((ROOT / "site/updates.json").read_text())
        self.assertEqual(u["atual"],
                         {"versao": "27.12.52", "build": 121})
        self.assertEqual(u["atualizacoes"][0]["versao"], "27.12.52")
        self.assertEqual(u["atualizacoes"][1]["versao"], "27.12.51")
        for rel in ("site/atualizacoes.html",
                    "os-image/config/rootfs-overlay/usr/share/cao/"
                    "atualizacoes.html"):
            self.assertIn('id="versao-27.12.50"',
                          (ROOT / rel).read_text())
        self.assertIn("27.12.52 · build 121",
                      (ROOT / "site/descarregar.html").read_text())

    def test_pixelcloud_comando_e_pasta(self):
        pc = load("cao-pixelcloud")
        self.assertEqual(pc.pixelcloud_url(env={}, home="/nada"),
                         "https://mcai14.github.io/PixelCloud/")
        self.assertEqual(
            pc.pixelcloud_url(
                env={"CAO_PIXELCLOUD_URL": "https://exemplo.pt/"},
                home="/nada"), "https://exemplo.pt/")
        # URL nao-https no env e ignorado (nunca abrir http).
        self.assertTrue(pc.pixelcloud_url(
            env={"CAO_PIXELCLOUD_URL": "http://mau.pt"},
            home="/nada").startswith("https://"))
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            folder = pc.ensure_folder(home / "PixelCloud")
            self.assertTrue((folder / "LE-ME-PixelCloud.txt").exists())
            src = home / "nota.txt"
            src.write_text("ola")
            dest, aviso = pc.add_file(src, folder)
            self.assertTrue(dest.exists())
            self.assertEqual(aviso, "")
            big = home / "grande.bin"
            big.write_bytes(b"x" * (6 * 1024 * 1024))
            _d, aviso = pc.add_file(big, folder)
            self.assertIn("5 MB", aviso)
            count, _total, grandes = pc.folder_stats(folder)
            self.assertGreaterEqual(count, 3)
            self.assertIn("grande.bin", grandes)
            texto = pc.estado_text(folder)
            self.assertIn("25 MB", texto)
            self.assertIn("nao ha sincronizacao em segundo plano",
                          texto)
            with self.assertRaises(FileNotFoundError):
                pc.add_file(home / "nao-existe.txt", folder)

    def test_pixelcloud_na_shell_e_update(self):
        shell = (BIN / "cao-shell").read_text()
        self.assertIn('("pixelcloud", "☁", "PixelCloud")', shell)
        self.assertIn("def app_pixelcloud", shell)
        self.assertIn('"cao-pixelcloud", "abrir"', shell)
        self.assertIn('"pixelcloud"', shell)  # dock/simples
        desktop = (OVERLAY / "usr/share/applications/"
                   "cao-pixelcloud.desktop").read_text()
        self.assertIn("Exec=cao-pixelcloud abrir", desktop)
        self.assertIn("Name=PixelCloud", desktop)
        update = (BIN / "cao-update").read_text()
        self.assertIn(
            "usr/share/applications/cao-pixelcloud.desktop", update)

    def test_explorador_um_so_nome(self):
        shell = (BIN / "cao-shell").read_text()
        self.assertIn('("ficheiros", "▤", "Explorador")', shell)
        self.assertIn('self.window("ficheiros", "Explorador"', shell)
        self.assertNotIn('"Ficheiros"', shell)
        self.assertNotIn("Explorador de ficheiros", shell)
        self.assertNotIn('("explorer", "◎"', shell)
        self.assertIn('"Explorador Pro"', shell)
        # Locais do Explorador incl. PixelCloud e Lixo.
        self.assertIn("☁ PixelCloud", shell)
        self.assertIn("🗑 Lixo", shell)

    def test_sem_linux_na_ui_mas_sobre_honesto(self):
        shell = (BIN / "cao-shell").read_text()
        self.assertIn("Loja do C_A OS", shell)
        self.assertNotIn("Debian Store", shell)
        self.assertNotIn("apps reais do Debian", shell)
        self.assertNotIn("patches do Debian", shell)
        # Excecao honesta: Sobre continua a dizer a base.
        self.assertIn("sistema Debian", shell)

    def test_dock_grupos_e_layout(self):
        ns = load_shell_helpers()
        grupos = ns["dock_groups"]([("a",)], [("b",)], [], [("c",)])
        self.assertEqual([g[0] for g in grupos],
                         ["fixas", "a-correr"])
        self.assertEqual(ns["dock_groups"]([("a",)], [], [], []),
                         [("fixas", [("a",)])])
        lay = ns["dock_layout"](1280, 10, n_separators=2)
        lay0 = ns["dock_layout"](1280, 10)
        self.assertGreater(lay["width"], lay0["width"])
        self.assertGreaterEqual(lay["label_font"], 9)
        nomes = {a[0]: a[2] for a in ns["ESSENTIAL_DOCK"]}
        self.assertEqual(nomes["ficheiros"], "Explorador")
        # Terminal nunca na dock essencial.
        self.assertNotIn("terminal", nomes)

    def test_lixo_restaurar_e_esvaziar(self):
        ns = load_shell_helpers()
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            ns["HOME"] = home
            trash = home / ".local" / "share" / "Trash"
            doc = home / "Documentos"
            doc.mkdir(parents=True)
            f = doc / "trabalho.txt"
            f.write_text("importante")
            # Apagar como o Explorador faz (guarda a origem).
            ns["desktop_trash"](f, trash_dir=trash)
            self.assertFalse(f.exists())
            items = ns["trash_items"](trash)
            self.assertEqual(len(items), 1)
            self.assertEqual(items[0]["name"], "trabalho.txt")
            self.assertEqual(items[0]["original"], str(f))
            self.assertGreater(items[0]["size"], 0)
            # Restaurar sem sobrescrever um ficheiro novo.
            f.write_text("novo")
            destino = ns["trash_restore"](items[0], trash_dir=trash)
            self.assertNotEqual(destino, f)
            self.assertEqual(destino.read_text(), "importante")
            self.assertEqual(f.read_text(), "novo")
            self.assertEqual(ns["trash_items"](trash), [])
            # Esvaziar conta o que apagou.
            g = doc / "outro.txt"
            g.write_text("x")
            ns["desktop_trash"](g, trash_dir=trash)
            self.assertEqual(ns["trash_empty"](trash), 1)
            self.assertEqual(ns["trash_count"](trash), 0)

    def test_janela_do_lixo_na_shell(self):
        shell = (BIN / "cao-shell").read_text()
        self.assertIn('self.window("lixo", "Lixo"', shell)
        self.assertIn("Restaurar o escolhido", shell)
        self.assertIn("Esvaziar o Lixo…", shell)
        self.assertIn('("lixo", "🗑", "Lixo")', shell)

    def test_cli_estado(self):
        with tempfile.TemporaryDirectory() as tmp:
            import os
            env = dict(os.environ, HOME=tmp)
            out = subprocess.run(
                [sys.executable, str(BIN / "cao-pixelcloud"),
                 "estado"], capture_output=True, text=True,
                timeout=20, env=env)
            self.assertEqual(out.returncode, 0)
            self.assertIn("PixelCloud", out.stdout)
            self.assertIn("5 MB", out.stdout)


if __name__ == "__main__":
    unittest.main()
