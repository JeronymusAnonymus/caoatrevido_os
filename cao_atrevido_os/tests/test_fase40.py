import importlib.util, json, os, pathlib, stat, subprocess, tempfile, unittest
BIN = pathlib.Path(__file__).resolve().parents[2] / "os-image/config/rootfs-overlay/usr/local/bin"
SHELL = BIN / "cao-shell"


def load(name):
    spec = importlib.util.spec_from_loader(name, loader=None)
    mod = importlib.util.module_from_spec(spec)
    code = (BIN / name).read_text()
    exec(compile(code, name, "exec"), mod.__dict__)
    return mod


class Fase40Updater(unittest.TestCase):
    def test_sync_copia_todos_cao_incluindo_novos(self):
        upd = load("cao-update")
        with tempfile.TemporaryDirectory() as td:
            td = pathlib.Path(td)
            overlay = td / "overlay"
            (overlay / "usr/local/bin").mkdir(parents=True)
            for name in ("cao", "cao-shell", "cao-kapes",
                         "cao-utilizadores", "cao-novo-futuro",
                         "outra-coisa"):
                (overlay / "usr/local/bin" / name).write_text("#!/bin/sh\n")
            dest = td / "dest"
            copied = upd.sync_overlay(overlay, dest)
            self.assertIn("cao-kapes", copied)
            self.assertIn("cao-utilizadores", copied)
            self.assertIn("cao-novo-futuro", copied)
            self.assertNotIn("outra-coisa", copied)
            for name in copied:
                f = dest / "usr/local/bin" / name
                self.assertTrue(f.exists(), name)
                self.assertEqual(stat.S_IMODE(f.stat().st_mode), 0o755)

    def test_overlay_real_tem_kapes_e_utilizadores(self):
        upd = load("cao-update")
        overlay = BIN.parents[2]  # rootfs-overlay
        names = [p.name for p in upd.overlay_commands(overlay)]
        self.assertIn("cao-kapes", names)
        self.assertIn("cao-utilizadores", names)
        self.assertGreater(len(names), 60)

    def test_aplicar_resincroniza_mesmo_latest_e_bare_claro(self):
        code = (BIN / "cao-update").read_text()
        self.assertIn("re-sincronizar todos os comandos cao*", code)
        self.assertIn("cao-update sozinho só verifica", code)
        self.assertIn("Para instalar: cao-update aplicar", code)
        # sem lista fixa antiga de 6
        self.assertNotIn('"usr/local/bin/cao-shell", "usr/local/bin/cao-loja"', code)


class Fase40MultiUser(unittest.TestCase):
    def test_criar_sem_sudo_por_defeito(self):
        users = load("cao-utilizadores")
        calls = []

        class R:
            returncode = 0
            stdout = ""
            stderr = ""

        def fake(cmd, **kw):
            calls.append((cmd, kw.get("input")))
            return R()

        code, msg = users.create_user("ana", "segredo1", runner=fake)
        self.assertEqual(code, 0)
        useradd = calls[0][0]
        self.assertEqual(useradd[0], "useradd")
        self.assertNotIn("sudo", ",".join(useradd))
        self.assertIn("sem sudo", msg)
        # password via chpasswd stdin, nunca no argv
        self.assertEqual(calls[1][0], ["chpasswd"])
        self.assertIn("ana:", calls[1][1])

    def test_criar_admin_so_explicito_e_nomes(self):
        users = load("cao-utilizadores")
        self.assertFalse(users.valid_name("Ana Maria"))
        self.assertFalse(users.valid_name("root"))
        self.assertTrue(users.valid_name("ana2"))
        calls = []

        class R:
            returncode = 0
            stdout = ""
            stderr = ""

        users.create_user("bruno", "segredo1", admin=True,
                          runner=lambda c, **k: (calls.append(c), R())[1])
        self.assertIn("sudo", ",".join(calls[0]))

    def test_prepare_home_kapes_isolado_700(self):
        users = load("cao-utilizadores")
        with tempfile.TemporaryDirectory() as td:
            home = pathlib.Path(td) / "ana"
            home.mkdir()
            users.prepare_home(home)
            self.assertEqual(stat.S_IMODE(home.stat().st_mode), 0o700)
            cfg = home / ".config/cao"
            self.assertEqual(stat.S_IMODE(cfg.stat().st_mode), 0o700)
            self.assertTrue((home / ".xinitrc").exists())
            self.assertIn("cao-shell", (home / ".xinitrc").read_text())
            # dicionario nunca criado/publicado daqui
            self.assertFalse((cfg / "kapes.json").exists())

    def test_kapes_por_conta_outro_user_sem_dicionario(self):
        # Miguel importa (falso); outra home nao tem nada e recusa
        with tempfile.TemporaryDirectory() as td:
            td = pathlib.Path(td)
            miguel = td / "miguel"; outro = td / "outro"
            for home, nick in ((miguel, "cao_atrevido"),
                               (outro, "outro")):
                (home / ".config/cao").mkdir(parents=True)
                (home / ".config/cao/identity.json").write_text(
                    json.dumps({"nick": nick}))
            src = td / "d.json"
            src.write_text(json.dumps({"ola": "xpto"}))

            def run(home, *args):
                return subprocess.run(
                    ["python3", str(BIN / "cao-kapes")] + list(args),
                    capture_output=True, text=True,
                    env=dict(os.environ, HOME=str(home)))

            self.assertIn("1 entradas", run(miguel, "importar", str(src)).stdout)
            dest = miguel / ".config/cao/kapes.json"
            self.assertEqual(stat.S_IMODE(dest.stat().st_mode), 0o600)
            self.assertEqual(
                stat.S_IMODE((miguel / ".config/cao").stat().st_mode), 0o700)
            r = run(outro, "estado")
            self.assertEqual(r.returncode, 1)
            self.assertIn("Recusado", r.stdout)
            self.assertFalse((outro / ".config/cao/kapes.json").exists())

    def test_multitasking_janelas(self):
        code = SHELL.read_text()
        for marker in ("def window_overview", "def alt_tab",
                       "Janelas abertas", "def restore_window",
                       "def minimize_focused", '"top-left"',
                       '"bottom-right"', "<Mod4-Left>",
                       "<Control-Alt-Tab>", "Indicador dock",
                       "minimizada"):
            self.assertIn(marker, code)
        # minimizar antigo reabria logo (after 10ms) - nao volta
        self.assertNotIn("after(10, lambda: self._dock_restore", code)

    def test_shell_contas_e_login_chooser(self):
        code = SHELL.read_text()
        self.assertIn("Utilizadores deste PC (multi-user)", code)
        self.assertIn("Criar utilizador (sem sudo)", code)
        self.assertIn("cao-utilizadores", code)
        self.assertIn("def human_users", code)
        self.assertIn("seletor de utilizador", code)
        self.assertIn("Shell._contas_multiuser = _contas_multiuser", code)


if __name__ == "__main__":
    unittest.main()
