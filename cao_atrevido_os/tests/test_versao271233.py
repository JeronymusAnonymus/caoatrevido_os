import importlib.util, json, os, subprocess, tempfile, unittest
from pathlib import Path
R = Path(__file__).resolve().parents[2]
OV = R / "os-image/config/rootfs-overlay"
BIN = OV / "usr/local/bin"
SHELL = (BIN / "cao-shell").read_text()


def load(name, path):
    spec = importlib.util.spec_from_loader(
        name, loader=None)
    mod = importlib.util.module_from_spec(spec)
    mod.__dict__["__file__"] = str(path)
    exec(compile(Path(path).read_text(), str(path), "exec"),
         mod.__dict__)
    return mod


class T(unittest.TestCase):
    def test_versao(self):
        v = json.loads((R / "os-image/VERSION.json").read_text())
        self.assertGreaterEqual(v["build"], 102)
        self.assertEqual(v["tag"], "stable")
        u = json.loads((R / "site/updates.json").read_text())
        self.assertGreaterEqual(u["atual"]["build"], 102)
        self.assertTrue(any(e["versao"] == "27.12.33"
                            for e in u["atualizacoes"]))

    def test_notificacoes_x_escape(self):
        # X no toast, centro e cartoes; Escape global; sino fecha
        self.assertGreaterEqual(SHELL.count('text="✕"'), 3)
        self.assertIn('bind_all("<Escape>"', SHELL)
        self.assertIn("_close_notifications", SHELL)
        self.assertIn("def dismiss(card=card, item=item)", SHELL)

    def test_dock_instaladas_e_lixo(self):
        self.assertIn("DOCK_FAVOURITES", SHELL)
        self.assertIn('startswith("ext:")', SHELL)
        self.assertIn("_ext_icon_image(app_id", SHELL)
        self.assertIn("def _open_trash", SHELL)
        self.assertIn("def _empty_trash", SHELL)
        self.assertIn("trash_count()", SHELL)

    def test_dock_pinned_ordem(self):
        # extrai dock_pinned/ESSENTIAL e prova: instaladas entram
        ns = {"Path": Path, "HOME": Path("/tmp")}
        start = SHELL.index("ESSENTIAL_DOCK = [")
        end = SHELL.index("# ---------- janelas externas")
        exec(SHELL[start:end], ns)
        apps = [(f"interna{i}", "◆", f"Interna {i}")
                for i in range(70)]
        apps += [("ext:discord.desktop", "◆", "Discord"),
                 ("lunar", "☾", "Lunar Client")]
        # 27.12.35: instalada so entra se interessante/fixada
        pinned = [a[0] for a in ns["dock_pinned"](
            apps, interesting_ids=["ext:discord.desktop"])]
        self.assertIn("ext:discord.desktop", pinned)
        self.assertIn("lunar", pinned)
        self.assertLessEqual(len(pinned), 24)
        self.assertEqual(
            [a[0] for a in ns["dock_pinned"](apps, safe=True)],
            [a[0] for a in ns["ESSENTIAL_DOCK"]])

    def test_login_blur_cara_desktop_depois(self):
        self.assertIn("_blurred_login_wallpaper", SHELL)
        self.assertIn("GaussianBlur", SHELL)
        self.assertIn("_avatar_photo", SHELL)
        self.assertIn("_user_avatar_path", SHELL)
        self.assertIn("_start_desktop_widgets", SHELL)
        # widgets ja nao arrancam no _fase7_start (antes do login)
        fase7 = SHELL[SHELL.index("def _fase7_start"):]
        fase7 = fase7[:fase7.index("\n\n\n")]
        self.assertNotIn("_desktop_widget", fase7)

    def test_abrir_tipos_novos(self):
        casos = [("a.rpm", "instalar"), ("a.snap", "instalar"),
                 ("a.flatpak", "instalar"), ("a.bat", "windows"),
                 ("a.cmd", "windows"), ("a.run", "executavel"),
                 ("a.elf", "executavel"), ("a.desktop", "atalho"),
                 ("a.7z", "instalar"), ("a.tar.bz2", "instalar"),
                 ("a.AppImage", "instalar"), ("a.exe", "windows")]
        for nome, esperado in casos:
            out = subprocess.run(
                ["python3", str(BIN / "cao-abrir"), "--tipo", nome],
                capture_output=True, text=True).stdout.strip()
            self.assertEqual(out, esperado, nome)
        with tempfile.TemporaryDirectory() as td:
            elf = Path(td) / "semextensao"
            elf.write_bytes(b"\x7fELF" + b"\0" * 32)
            out = subprocess.run(
                ["python3", str(BIN / "cao-abrir"), "--tipo", str(elf)],
                capture_output=True, text=True).stdout.strip()
            self.assertEqual(out, "executavel")
            pe = Path(td) / "setup"
            pe.write_bytes(b"MZ" + b"\0" * 32)
            out = subprocess.run(
                ["python3", str(BIN / "cao-abrir"), "--tipo", str(pe)],
                capture_output=True, text=True).stdout.strip()
            self.assertEqual(out, "windows")

    def test_autorizacao_e_mime(self):
        abrir = (BIN / "cao-abrir").read_text()
        self.assertIn("def autorizar", abrir)
        self.assertIn("faça alterações", abrir)
        self.assertIn("SHA-256", abrir)
        self.assertIn("permissoes(p)", abrir)
        mime = (OV / "etc/xdg/mimeapps.list").read_text()
        for m in ("application/x-executable=cao-abrir.desktop",
                  "application/x-rpm=cao-abrir.desktop",
                  "application/vnd.snap=cao-abrir.desktop"):
            self.assertIn(m, mime)
        upd = (BIN / "cao-update").read_text()
        self.assertIn("etc/xdg/mimeapps.list", upd)


if __name__ == "__main__":
    unittest.main()
