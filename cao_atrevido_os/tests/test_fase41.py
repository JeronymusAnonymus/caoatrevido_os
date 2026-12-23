import importlib.util
import json
import pathlib
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[2]
BIN = ROOT / "os-image/config/rootfs-overlay/usr/local/bin"
OVERLAY = ROOT / "os-image/config/rootfs-overlay"
SHELL = (BIN / "cao-shell").read_text()


def load(name):
    spec = importlib.util.spec_from_loader(name, loader=None)
    mod = importlib.util.module_from_spec(spec)
    exec(compile((BIN / name).read_text(), name, "exec"), mod.__dict__)
    return mod


class Fase41Reboot(unittest.TestCase):
    def test_reboot_countdown_e_cancelavel(self):
        upd = load("cao-update")
        calls = []

        class R:
            returncode = 0

        ok = upd.reboot_after_update(
            countdown=3, runner=lambda c: (calls.append(c), R())[1],
            sleep=lambda s: None)
        self.assertTrue(ok)
        self.assertIn(["systemctl", "reboot"], calls)

        def cancel(_s):
            raise KeyboardInterrupt

        calls.clear()
        ok = upd.reboot_after_update(
            countdown=3, runner=lambda c: (calls.append(c), R())[1],
            sleep=cancel)
        self.assertFalse(ok)
        self.assertEqual(calls, [])

    def test_aplicar_reinicia_sem_reiniciar_e_falha_nao(self):
        code = (BIN / "cao-update").read_text()
        self.assertIn("--sem-reiniciar", code)
        self.assertIn("reboot_after_update()", code)
        self.assertIn("NÃO reinicio automaticamente", code)
        self.assertIn("REINICIA automaticamente", code)


class Fase41Scroll(unittest.TestCase):
    def test_dispatcher_global_e_scrollable(self):
        for marker in ("def _wheel_dispatch", "def _scrollable",
                       '"<Button-4>"', '"<Button-5>"',
                       "_cao_scroll_canvas",
                       "Launchpad rola com a roda",
                       "TODAS as apps rolam com a roda"):
            self.assertIn(marker, SHELL)
        # bind_all antigo das Definicoes (substituia/morria) fora
        self.assertNotIn('canvas.bind_all("<Button-5>"', SHELL)
        # Listbox/Text nao sao roubados
        self.assertIn('"Listbox", "Text"', SHELL)


class Fase41Boot(unittest.TestCase):
    def test_plymouth_logo_linha_password(self):
        script = (OVERLAY / "usr/share/plymouth/themes/cao/"
                  "cao.script").read_text()
        for marker in ('Image("bootlogo.png")', "show_line",
                       "SetDisplayPasswordFunction",
                       "SetDisplayQuestionFunction",
                       "SetMessageFunction",
                       "Window.GetWidth() - img.GetWidth() - 16",
                       "Window.GetHeight() - img.GetHeight() - 12"):
            self.assertIn(marker, script)

    def test_grub_quiet_splash_instalado_e_iso(self):
        installer = (BIN / "cao-instalar").read_text()
        self.assertIn("quiet splash loglevel=0", installer)
        self.assertIn("plymouth-set-default-theme cao", installer)
        grub = (ROOT / "os-image/config/grub.cfg").read_text()
        self.assertIn("quiet splash", grub)
        profile = (OVERLAY / "home/cao/.bash_profile").read_text()
        self.assertIn("bootlogo fica no ecra", profile)
        xinitrc = (OVERLAY / "home/cao/.xinitrc").read_text()
        self.assertIn("plymouth quit --retain-splash", xinitrc)
        override = (OVERLAY / "etc/systemd/system/"
                    "plymouth-quit.service.d/cao.conf").read_text()
        self.assertIn("ExecStart=/bin/true", override)

    def test_update_sincroniza_boot_e_grub(self):
        upd = load("cao-update")
        with tempfile.TemporaryDirectory() as td:
            dest = pathlib.Path(td) / "dest"
            (dest / "home/cao").mkdir(parents=True)
            (dest / "home/cao/.xinitrc").write_text("meu\n")
            (dest / "opt/cao-os").mkdir(parents=True)
            (dest / "opt/cao-os/bootlogo.png").write_bytes(b"PNG")
            copied = upd.sync_overlay(OVERLAY, dest)
            self.assertIn("cao-kapes", copied)
            theme = dest / "usr/share/plymouth/themes/cao"
            self.assertTrue((theme / "cao.script").exists())
            self.assertEqual((theme / "bootlogo.png").read_bytes(),
                             b"PNG")
            self.assertTrue((dest / "home/cao/.xinitrc.bak-cao41")
                            .exists())
            grub = dest / "etc/default/grub"
            grub.parent.mkdir(parents=True, exist_ok=True)
            grub.write_text(
                'GRUB_CMDLINE_LINUX_DEFAULT="cao.mode=graphical"\n')
            warnings = upd.ensure_boot_splash(dest)
            self.assertEqual(warnings, [])
            text = grub.read_text()
            for flag in ("quiet", "splash", "loglevel=0"):
                self.assertIn(flag, text)
            conf = (dest / "etc/plymouth/plymouthd.conf").read_text()
            self.assertIn("Theme=cao", conf)

    def test_versao_39_41(self):
        v = json.loads((ROOT / "os-image/VERSION.json").read_text())
        self.assertEqual((v["version"], v["build"]), ("27.12.5", 74))


if __name__ == "__main__":
    unittest.main()
