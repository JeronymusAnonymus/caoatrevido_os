"""Marcadores da imagem Linux (os-image/): fases 1-6.

A prova a sério é o arranque em QEMU; estes testes garantem que as
peças prometidas no README continuam na receita (pacotes, shell,
updater, versão) e que nenhum binário entra no repo.
"""
import json
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
OS_IMAGE = REPO / "os-image"
SHELL = (OS_IMAGE / "config/rootfs-overlay/usr/local/bin/cao-shell")


class LinuxImageTests(unittest.TestCase):
    def test_version_manifest_matches_image_release(self):
        manifest = json.loads((OS_IMAGE / "VERSION.json").read_text())
        release = {}
        for line in (OS_IMAGE / "config/rootfs-overlay/etc/cao-os-release"
                     ).read_text().splitlines():
            if "=" in line:
                key, value = line.split("=", 1)
                release[key.lower()] = value
        self.assertEqual(manifest["version"], release["version"])
        self.assertEqual(str(manifest["build"]), release["build"])
        self.assertTrue(manifest["description"])

    def test_phase5_packages_present(self):
        packages = (OS_IMAGE / "config/packages.txt").read_text()
        for pkg in ("pipewire", "wireplumber", "pipewire-pulse",
                    "pipewire-alsa", "alsa-utils", "pavucontrol",
                    "scrot", "x11-xserver-utils", "ffmpeg", "clamav"):
            self.assertIn(pkg, packages)

    def test_shell_phase5_features(self):
        shell = SHELL.read_text()
        for marker in ("def power_menu", "def lock_screen",
                       "def notifications_centre", "def notify",
                       "def screenshot", "def alt_tab",
                       "Bluetooth", "Personalização", "wpctl", "cao-wifi",
                       "xrandr", "app_captura", "app_shield",
                       "Patches do sistema"):
            self.assertIn(marker, shell)

    def test_no_binaries_in_os_image(self):
        for path in OS_IMAGE.rglob("*"):
            if "out" in path.parts or "build" in path.parts:
                continue
            if path.is_file():
                self.assertNotIn(path.suffix, (".iso", ".img", ".png",
                                               ".deb", ".AppImage"),
                                 str(path))

    def test_phase13_gaming(self):
        jogos = (OS_IMAGE / "config/rootfs-overlay/usr/local/bin/cao-jogos")
        text = jogos.read_text()
        for marker in ("equilibrado", "desempenho", "competitivo",
                       "gamemoderun", "MANGOHUD", "swappiness",
                       "scaling_governor", "thermal_zone", "zram",
                       "reverter", "sem promessas de FPS"):
            self.assertIn(marker, text)
        shell = SHELL.read_text()
        self.assertIn("def show_jogos", shell)
        self.assertIn('"jogos"', shell)
        packages = (OS_IMAGE / "config/packages.txt").read_text()
        for pkg in ("gamemode", "mangohud", "mesa-vulkan-drivers",
                    "zram-tools"):
            self.assertIn(pkg, packages)


class UpdaterPatchesTests(unittest.TestCase):
    def test_parse_upgradable_fixture(self):
        from importlib.machinery import SourceFileLoader
        import importlib.util
        path = (OS_IMAGE / "config/rootfs-overlay/usr/local/bin/cao-update")
        spec = importlib.util.spec_from_loader(
            "cao_update", SourceFileLoader("cao_update", str(path)))
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        fixture = (
            "Listing... Done\n"
            "openssl/trixie-security 3.5.1-1 amd64 "
            "[upgradable from: 3.5.0-1]\n"
            "curl/trixie 8.14.1-2 amd64 [upgradable from: 8.14.0]\n")
        self.assertEqual(module.parse_upgradable(fixture),
                         [("openssl", "3.5.1-1"), ("curl", "8.14.1-2")])
        self.assertEqual(module.parse_upgradable("Listing... Done\n"), [])

    def test_updater_dpkg_recovery_no_false_success(self):
        script = (OS_IMAGE / "config/rootfs-overlay/usr/local/bin/"
                  "cao-update").read_text()
        for marker in ("dpkg\", \"--configure\", \"-a",
                       "install\", \"-f\", \"-y",
                       "NEEDRESTART_MODE", "UCF_FORCE_CONFFOLD",
                       "DPkg::Lock::Timeout", "--force-confold",
                       "Patches NÃO aplicados", "recover_dpkg",
                       "sync_overlay", "overlay_commands"):
            self.assertIn(marker, script)

    def test_antivirus_eicar_marker(self):
        script = (OS_IMAGE / "config/rootfs-overlay/usr/local/bin/"
                  "cao-antivirus").read_text()
        self.assertIn("EICAR-STANDARD", script)
        self.assertIn("quarantine", script)


class Phase6InstallerTests(unittest.TestCase):
    INSTALLER = (OS_IMAGE / "config/rootfs-overlay/usr/local/bin/cao-instalar")

    def test_phase6_packages_present(self):
        packages = (OS_IMAGE / "config/packages.txt").read_text()
        for pkg in ("os-prober", "ntfs-3g", "cryptsetup",
                    "cryptsetup-initramfs"):
            self.assertIn(pkg, packages)

    def test_installer_modes_and_safety(self):
        script = self.INSTALLER.read_text()
        for marker in ("Instalar ao lado de", "Escolher partição",
                       "Apagar o disco inteiro", "prepare_lado",
                       "prepare_particao", "prepare_apagar",
                       "luksFormat --type luks2", "GRUB_DISABLE_OS_PROBER=false",
                       "bootmgfw.efi", "BitLocker", "Diminuir",
                       "nunca formato a ESP", "menos de 8 GB",
                       "CAO_INSTALLER_MODE", "CAO_INSTALLER_PART",
                       "CAO_INSTALLER_ENCRYPT"):
            self.assertIn(marker, script)

    def test_unlock_prompt_hook_pt(self):
        hook = (OS_IMAGE / "config/rootfs-overlay/etc/initramfs-tools"
                "/hooks/zz-cao-crypt-pt").read_text()
        self.assertIn("Desbloqueia o disco encriptado", hook)


if __name__ == "__main__":
    unittest.main()


class Phase7SketchTests(unittest.TestCase):
    def _shell_module(self):
        from importlib.machinery import SourceFileLoader
        import importlib.util
        spec = importlib.util.spec_from_loader(
            "cao_shell", SourceFileLoader("cao_shell", str(SHELL)))
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module

    def test_phase7_markers(self):
        shell = SHELL.read_text()
        for marker in ("Hey!", "Starting…", "Local Profile", "Tag: ADMIN",
                       "Forgot?", "Ask PAixel", "HELLO.",
                       "Let's begin our journey!", "HACKED WARNING",
                       "app_atalhos", "app_feedback", "app_wiki",
                       "app_mail", "app_mensagens", "app_encrypter",
                       "app_noter", "app_assistente", "Chave USB",
                       "PIN de início de sessão", "_find_usb_key",
                       "Central de Controlo", "lock-wallpaper.png",
                       "Prime uma tecla ou clica para iniciar sessão",
                       "_lock_wallpaper_path", "_pt_date",
                       "/usr/share/cao/lock-wallpaper.png"):
            self.assertIn(marker, shell)

    def test_pin_pbkdf2_roundtrip(self):
        module = self._shell_module()
        salt = "00" * 16
        self.assertEqual(module._pbkdf2("1234", salt),
                         module._pbkdf2("1234", salt))
        self.assertNotEqual(module._pbkdf2("1234", salt),
                            module._pbkdf2("9999", salt))

    def test_usb_key_detection(self):
        import hashlib
        import os
        import tempfile
        module = self._shell_module()
        with tempfile.TemporaryDirectory() as tmp:
            secret = "segredo-de-teste"
            (Path(tmp) / ".cao-usb-key").write_text(secret)
            cfg = {"usb_key_hash":
                   hashlib.sha256(secret.encode()).hexdigest()}
            old = os.environ.get("CAO_USB_KEY_DIR")
            os.environ["CAO_USB_KEY_DIR"] = tmp
            try:
                self.assertIsNotNone(module._find_usb_key(cfg))
                cfg["usb_key_hash"] = "0" * 64
                self.assertIsNone(module._find_usb_key(cfg))
            finally:
                if old is None:
                    os.environ.pop("CAO_USB_KEY_DIR", None)
                else:
                    os.environ["CAO_USB_KEY_DIR"] = old


class Phase9AppsTests(unittest.TestCase):
    def test_phase9_apps_present(self):
        shell = (OS_IMAGE / "config/rootfs-overlay/usr/local/bin"
                 / "cao-shell").read_text()
        for marker in ("app_explorer", "results found!", ".caonote",
                       ".caosys", ".caourl", "C-A OS (C-A:",
                       "app_memorias", "Review your memories",
                       "Week {week}", "app_personalizacao",
                       "USC Member Premium", "C_A Member Premium",
                       "official MCRAFT PLAYER", "The BEST"):
            self.assertIn(marker, shell)


class Phase10FeaturesTests(unittest.TestCase):
    def test_200_plus_features_catalogued_and_wired(self):
        shell = (OS_IMAGE / "config/rootfs-overlay/usr/local/bin"
                 / "cao-shell").read_text()
        for marker in ("FEATURE_CATALOG", "feature_catalog",
                       "_run_feature", "app_funcionalidades",
                       "_desktop_widgets_fase10", "_paixel_prompt",
                       "_paixel_import", "export_week", "sync_export",
                       "Criar {label}", "por ler"):
            self.assertIn(marker, shell)
        start = shell.index("def _build_feature_catalog")
        end = shell.index("def _export_memories_text")
        ns = {"ACCENTS": {"laranja": 1, "azul": 1, "roxo": 1,
                          "verde": 1, "rosa": 1}}
        exec(shell[start:end], ns)
        feats = ns["FEATURE_CATALOG"]
        self.assertGreaterEqual(len(feats), 10000)
        generated = [f for f in feats if f.get("generated")]
        self.assertGreaterEqual(len(generated), 10000)
        # Fase 12: espalhadas pelas 13 areas, nao so na app indice
        for area in ("Terminal", "Desktop", "Dock", "Explorer",
                     "Definicoes", "Barra de menus",
                     "Central de Controlo", "Notificacoes",
                     "Widgets", "Shield", "Lock/Login",
                     "Instalador", "Updater"):
            self.assertGreaterEqual(
                len([f for f in generated if f["area"] == area]),
                1000, area)
        areas = {f["area"] for f in feats}
        for area in ("Definicoes", "Explorer", "Desktop", "Dock",
                     "Barra de menus", "Central de Controlo",
                     "Notificacoes", "Terminal", "Atalhos", "Widgets",
                     "Lock/Login", "Instalador", "Updater", "Shield",
                     "Apps"):
            self.assertIn(area, areas)
        for marker in ("features_for_area", "_feature_menu",
                       "Control-Alt-d", "Control-Alt-e"):
            self.assertIn(marker, shell)
        self.assertEqual(len({f["id"] for f in feats}), len(feats))
        self.assertEqual(len({f["title"] for f in feats}), len(feats))
        kinds = {f["kind"] for f in feats}
        for kind in kinds:
            self.assertIn(f'"{kind}"', shell)

    def test_autobuild_paixel_import_validation(self):
        cli = (OS_IMAGE / "config/rootfs-overlay/usr/local/bin"
               / "cao-autobuild").read_text()
        for marker in ("PAIXEL_PROMPT", "validate_import",
                       '"prompt"', "--stdin"):
            self.assertIn(marker, cli)


class Phase14PrinterTests(unittest.TestCase):
    def test_cups_printer_cli_and_settings(self):
        cli = (OS_IMAGE / "config/rootfs-overlay/usr/local/bin"
               / "cao-imprimir").read_text()
        for marker in ("cao-imprimir", "lpstat", '"lp"', "predefinida",
                       "fila", "cancelar", "teste", "resultado",
                       "autobuild", "memorias", "relatorio", "testes",
                       "Pre-visualizacao", "Imprimir? [s/N]",
                       "--confirmar", "--guardar", "adicionar-nota",
                       "localhost:631"):
            self.assertIn(marker, cli)
        shell = (OS_IMAGE / "config/rootfs-overlay/usr/local/bin"
                 / "cao-shell").read_text()
        for marker in ("show_impressoras", "Impressoras",
                       "cao-imprimir", "Pagina de teste",
                       "Fila de impressao"):
            self.assertIn(marker, shell)
        packages = (OS_IMAGE / "config/packages.txt").read_text()
        for pkg in ("cups", "cups-client", "cups-filters",
                    "printer-driver-all", "avahi-daemon"):
            self.assertIn(pkg, packages)
        setup = (OS_IMAGE / "config/chroot-setup.sh").read_text()
        self.assertIn("cups.service", setup)
        self.assertIn("lpadmin", setup)


class Phase15ScannerTests(unittest.TestCase):
    def test_sane_scanner_cli_and_settings(self):
        cli = (OS_IMAGE / "config/rootfs-overlay/usr/local/bin"
               / "cao-scanner").read_text()
        for marker in ("cao-scanner", "scanimage", "listar",
                       "digitalizar", "pdf", "predefinido", "ultimas",
                       "digitalizacoes", "Nenhum scanner detetado",
                       "--confirmar", "--resolucao", "--paginas",
                       "sane-airscan", "pages_to_pdf"):
            self.assertIn(marker, cli)
        shell = (OS_IMAGE / "config/rootfs-overlay/usr/local/bin"
                 / "cao-shell").read_text()
        for marker in ("show_scanner", "Scanner", "cao-scanner",
                       "Digitalizar imagem", "Digitalizar para PDF"):
            self.assertIn(marker, shell)
        packages = (OS_IMAGE / "config/packages.txt").read_text()
        for pkg in ("sane-utils", "sane-airscan", "simple-scan"):
            self.assertIn(pkg, packages)
        setup = (OS_IMAGE / "config/chroot-setup.sh").read_text()
        self.assertIn("scanner cao", setup)
        self.assertIn("cao-scanner", setup)
        manifest = json.loads((OS_IMAGE / "VERSION.json").read_text())
        # Fase 16 subiu a versao; o scanner continua presente.
        self.assertEqual((manifest["version"], manifest["build"]),
                         ("27.12.5", 74))

    def test_scanner_no_device_and_fake_scan(self):
        import os
        import subprocess
        import sys
        import tempfile
        cli = str(OS_IMAGE / "config/rootfs-overlay/usr/local/bin"
                  / "cao-scanner")
        with tempfile.TemporaryDirectory() as tmp:
            env = dict(os.environ, CAO_SCANNER_DIR=tmp + "/out",
                       CAO_SCANNER_CONFIG=tmp + "/cfg.json",
                       PATH="/usr/bin:/bin")
            # Sem scanimage no PATH: honesto, sem fingir.
            res = subprocess.run([sys.executable, cli, "listar"],
                                 capture_output=True, text=True, env=env)
            if "scanimage" not in os.listdir("/usr/bin"):
                self.assertEqual(res.returncode, 1)
                self.assertIn("SANE nao", res.stdout)
            # scanimage falso: lista + digitaliza PNG real + PDF.
            bindir = Path(tmp) / "bin"; bindir.mkdir()
            fake = bindir / "scanimage"
            fake.write_text(
                "#!/usr/bin/env python3\n"
                "import sys\n"
                "from PIL import Image\n"
                "if '-L' in sys.argv:\n"
                "    print(\"device `test:0' is a C_A Scanner de teste\")\n"
                "else:\n"
                "    Image.new('RGB', (64, 48), 'white')"
                ".save(sys.stdout.buffer, 'PNG')\n")
            fake.chmod(0o755)
            env["PATH"] = f"{bindir}:/usr/bin:/bin"
            res = subprocess.run([sys.executable, cli, "listar"],
                                 capture_output=True, text=True, env=env)
            self.assertEqual(res.returncode, 0, res.stdout + res.stderr)
            self.assertIn("test:0", res.stdout)
            res = subprocess.run(
                [sys.executable, cli, "digitalizar", "--confirmar",
                 "--nome", "teste"], capture_output=True, text=True,
                env=env)
            self.assertEqual(res.returncode, 0, res.stdout + res.stderr)
            pngs = list((Path(tmp) / "out").glob("*-teste.png"))
            self.assertEqual(len(pngs), 1)
            self.assertGreater(pngs[0].stat().st_size, 0)
            res = subprocess.run(
                [sys.executable, cli, "pdf", "--confirmar",
                 "--paginas", "2", "--nome", "doc"],
                capture_output=True, text=True, env=env)
            self.assertEqual(res.returncode, 0, res.stdout + res.stderr)
            pdfs = list((Path(tmp) / "out").glob("*-doc.pdf"))
            self.assertEqual(len(pdfs), 1)
            self.assertTrue(pdfs[0].read_bytes().startswith(b"%PDF"))


class Phase16BackupClipboardFocusTests(unittest.TestCase):
    BIN = OS_IMAGE / "config/rootfs-overlay/usr/local/bin"

    def _run(self, cli, args, env, stdin=""):
        import os
        import subprocess
        import sys
        full = dict(os.environ)
        full.update(env)
        return subprocess.run(
            [sys.executable, str(self.BIN / cli)] + args,
            capture_output=True, text=True, env=full, input=stdin)

    def test_phase16_markers_and_version(self):
        shell = SHELL.read_text()
        for marker in ("app_clipboard", "app_foco", "_poll_clipboard",
                       "_focus_active", "_clipboard_add",
                       "show_backup_foco", "Backup e foco",
                       "cao-backup", "cao-clipboard", "cao-foco",
                       '"clipboard"', '"foco"', "focus_label",
                       "do_not_disturb"):
            self.assertIn(marker, shell)
        for cli, markers in (
                ("cao-backup", ("criar", "listar", "restaurar",
                                "verificar", "tar.gz", "sha256",
                                "--com-documentos", "--confirmar",
                                "copia de seguranca")),
                ("cao-clipboard", ("listar", "adicionar", "capturar",
                                   "copiar", "apagar", "limpar",
                                   "xclip", "MAX_ENTRIES")),
                ("cao-foco", ("ligar", "desligar", "alternar",
                              "estado", "--sem-temporizador",
                              "foco.json"))):
            text = (self.BIN / cli).read_text()
            for marker in markers:
                self.assertIn(marker, text, f"{cli}: {marker}")
        packages = (OS_IMAGE / "config/packages.txt").read_text()
        self.assertIn("xclip", packages)
        setup = (OS_IMAGE / "config/chroot-setup.sh").read_text()
        for cli in ("cao-backup", "cao-clipboard", "cao-foco"):
            self.assertIn(cli, setup)
        manifest = json.loads((OS_IMAGE / "VERSION.json").read_text())
        self.assertEqual((manifest["version"], manifest["build"]),
                         ("27.12.5", 74))

    def test_backup_create_verify_restore_and_safety(self):
        import tarfile
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp) / "home"
            (home / ".config/cao").mkdir(parents=True)
            (home / ".local/share/cao").mkdir(parents=True)
            (home / "Documentos").mkdir()
            (home / ".config/cao-shell.json").write_text(
                '{"accent": "azul"}')
            (home / ".config/cao/identity.json").write_text("{}")
            (home / ".local/share/cao/clipboard.json").write_text(
                "segredo-nao-entra")
            (home / "Documentos/a.txt").write_text("doc")
            env = {"CAO_BACKUP_HOME": str(home)}
            res = self._run("cao-backup", ["criar", "--nome", "teste"],
                            env)
            self.assertEqual(res.returncode, 0, res.stdout + res.stderr)
            backups = list((home / "Backups/cao").glob("*.tar.gz"))
            self.assertEqual(len(backups), 1)
            with tarfile.open(backups[0]) as tar:
                names = tar.getnames()
            self.assertIn("home/.config/cao-shell.json", names)
            self.assertIn("cao-backup.json", names)
            # Privacidade: clipboard e documentos (sem flag) fora.
            self.assertNotIn("home/.local/share/cao/clipboard.json",
                             names)
            self.assertNotIn("home/Documentos/a.txt", names)
            res = self._run("cao-backup", ["verificar", "ultimo"], env)
            self.assertEqual(res.returncode, 0, res.stdout)
            self.assertIn("OK:", res.stdout)
            # Sem confirmacao (EOF) nao restaura nada.
            (home / ".config/cao-shell.json").write_text("MUDOU")
            res = self._run("cao-backup", ["restaurar", "ultimo"], env)
            self.assertEqual(res.returncode, 0, res.stdout)
            self.assertIn("Cancelado", res.stdout)
            self.assertEqual(
                (home / ".config/cao-shell.json").read_text(), "MUDOU")
            # Com --confirmar repoe e guarda copia de seguranca.
            res = self._run(
                "cao-backup",
                ["restaurar", backups[0].name, "--confirmar"], env)
            self.assertEqual(res.returncode, 0, res.stdout + res.stderr)
            self.assertEqual(
                (home / ".config/cao-shell.json").read_text(),
                '{"accent": "azul"}')
            self.assertTrue(list(
                (home / "Backups/cao").glob(
                    "cao-backup-seguranca-*.tar.gz")))
            # Arquivo malicioso com .. e recusado.
            evil = home / "Backups/cao/evil.tar.gz"
            import io
            with tarfile.open(evil, "w:gz") as tar:
                for name, data in (("home/../fora.txt", b"x"),
                                   ("cao-backup.json", b"{}")):
                    info = tarfile.TarInfo(name)
                    info.size = len(data)
                    tar.addfile(info, io.BytesIO(data))
            res = self._run("cao-backup", ["verificar", "evil"], env)
            self.assertEqual(res.returncode, 1)
            self.assertIn("recusado", res.stdout)
            self.assertFalse((Path(tmp) / "fora.txt").exists())

    def test_clipboard_and_focus_clis(self):
        import tempfile
        import time as _time
        with tempfile.TemporaryDirectory() as tmp:
            clip = {"CAO_CLIPBOARD_FILE": tmp + "/clipboard.json",
                    "PATH": "/nonexistent"}
            for text in ("primeiro", "segundo", "primeiro"):
                res = self._run("cao-clipboard",
                                ["adicionar", text], clip)
                self.assertEqual(res.returncode, 0, res.stdout)
            res = self._run("cao-clipboard", ["listar"], clip)
            linhas = res.stdout.strip().splitlines()
            # Dedupe: "primeiro" repetido sobe, so 2 entradas.
            self.assertEqual(len(linhas), 2)
            self.assertIn("primeiro", linhas[0])
            res = self._run("cao-clipboard", ["mostrar", "2"], clip)
            self.assertEqual(res.stdout.strip(), "segundo")
            # Sem xclip no PATH: honesto, mostra o texto.
            res = self._run("cao-clipboard", ["copiar", "1"], clip)
            self.assertEqual(res.returncode, 1)
            self.assertIn("primeiro", res.stdout)
            res = self._run("cao-clipboard", ["apagar", "2"], clip)
            self.assertEqual(res.returncode, 0, res.stdout)
            res = self._run("cao-clipboard", ["limpar"], clip)
            self.assertIn("Cancelado", res.stdout)
            res = self._run("cao-clipboard",
                            ["limpar", "--confirmar"], clip)
            self.assertEqual(res.returncode, 0, res.stdout)
            res = self._run("cao-clipboard", ["listar"], clip)
            self.assertIn("vazio", res.stdout)

            foco = {"CAO_FOCO_FILE": tmp + "/foco.json"}
            res = self._run("cao-foco", ["estado"], foco)
            self.assertIn("desligado", res.stdout)
            res = self._run("cao-foco", ["ligar", "25"], foco)
            self.assertEqual(res.returncode, 0, res.stdout)
            self.assertIn("25", res.stdout)
            res = self._run("cao-foco", ["estado"], foco)
            self.assertIn("LIGADO", res.stdout)
            self.assertIn("faltam", res.stdout)
            res = self._run("cao-foco", ["alternar"], foco)
            self.assertIn("desligado", res.stdout)
            res = self._run("cao-foco", ["ligar", "9999"], foco)
            self.assertEqual(res.returncode, 2)
            # Expirado conta como desligado.
            Path(tmp, "foco.json").write_text(json.dumps(
                {"ativo": True, "ate": _time.time() - 10}))
            res = self._run("cao-foco", ["estado"], foco)
            self.assertIn("terminou", res.stdout)

    def test_shell_focus_and_clipboard_helpers(self):
        import os
        import tempfile
        import time as _time
        from importlib.machinery import SourceFileLoader
        import importlib.util
        with tempfile.TemporaryDirectory() as tmp:
            old = {k: os.environ.get(k) for k in
                   ("CAO_FOCO_FILE", "CAO_CLIPBOARD_FILE")}
            os.environ["CAO_FOCO_FILE"] = tmp + "/foco.json"
            os.environ["CAO_CLIPBOARD_FILE"] = tmp + "/clip.json"
            try:
                spec = importlib.util.spec_from_loader(
                    "cao_shell16", SourceFileLoader(
                        "cao_shell16", str(SHELL)))
                module = importlib.util.module_from_spec(spec)
                spec.loader.exec_module(module)
                self.assertFalse(module._focus_active())
                module._focus_set(25)
                self.assertTrue(module._focus_active())
                self.assertFalse(module._focus_active(
                    now=_time.time() + 26 * 60))
                self.assertTrue(
                    module._focus_state(
                        now=_time.time() + 26 * 60)["expirado"])
                module._focus_set(None)
                self.assertFalse(module._focus_active())
                self.assertTrue(module._clipboard_add("ola"))
                self.assertTrue(module._clipboard_add("mundo"))
                self.assertTrue(module._clipboard_add("ola"))
                entries = module._clipboard_load()
                self.assertEqual([e["text"] for e in entries],
                                 ["ola", "mundo"])
                self.assertFalse(module._clipboard_add("   "))
            finally:
                for key, value in old.items():
                    if value is None:
                        os.environ.pop(key, None)
                    else:
                        os.environ[key] = value


class Phase17IconsTests(unittest.TestCase):
    """Icones exclusivos gerados no build (make-icons.py)."""

    def _generator(self):
        from importlib.machinery import SourceFileLoader
        import importlib.util
        path = OS_IMAGE / "config/make-icons.py"
        spec = importlib.util.spec_from_loader(
            "make_icons", SourceFileLoader("make_icons", str(path)))
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module

    def test_every_app_and_category_has_unique_icon(self):
        import re
        gen = self._generator()
        shell = SHELL.read_text()
        # IDs das apps base do shell (apps() + autobuild admin).
        base = shell[shell.index("def apps(self"):
                     shell.index("def _third_party_apps")]
        app_ids = re.findall(r'\("([a-z]+)",', base)
        self.assertGreaterEqual(len(app_ids), 29)
        for app_id in app_ids:
            icon_id = {"musica": "musica-app",
                       "imagem": "imagem-app",
                       "video": "video-app"}.get(app_id,
                                                   app_id)
            self.assertIn(icon_id, gen.ICONS, app_id)
            self.assertEqual(gen.ICONS[icon_id][1], "apps")
        # Categorias das Definicoes -> def-<categoria>.
        cats = shell[shell.index("categories = ["):]
        cats = cats[:cats.index("renderers =")]
        for key in re.findall(r'\("([a-z]+)",', cats):
            self.assertIn("def-" + key, gen.ICONS, key)
        # Tipos de ficheiro + extras do sistema.
        for icon_id in ("pasta", "ficheiro", "caonote", "caosys",
                        "caourl", "imagem", "musica", "video",
                        "arquivo", "cao", "lixo", "ext", "pesquisa",
                        "notificacoes", "som"):
            self.assertIn(icon_id, gen.ICONS, icon_id)
        # Um glifo proprio por icone (nada repetido).
        glyphs = [v[4] for v in gen.ICONS.values()]
        self.assertEqual(len(glyphs), len(set(glyphs)))
        for glyph in glyphs:
            self.assertIn(glyph, gen.GLYPHS)

    def test_generated_pngs_unique_and_manifest(self):
        import hashlib
        import tempfile
        gen = self._generator()
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "icons"
            out.mkdir()
            hashes = set()
            for icon_id in gen.ICONS:
                img = gen.make_icon(icon_id, 128)
                self.assertEqual(img.size, (128, 128), icon_id)
                self.assertEqual(img.mode, "RGBA", icon_id)
                # Cantos transparentes (quadrado arredondado).
                self.assertEqual(img.getpixel((0, 0))[3], 0, icon_id)
                hashes.add(hashlib.sha256(img.tobytes()).hexdigest())
            self.assertEqual(len(hashes), len(gen.ICONS))
            # CLI completa: PNGs + manifest.json coerentes.
            import subprocess
            import sys
            res = subprocess.run(
                [sys.executable, str(OS_IMAGE / "config/make-icons.py"),
                 str(out), "--size", "64"],
                capture_output=True, text=True)
            self.assertEqual(res.returncode, 0, res.stdout + res.stderr)
            manifest = json.loads((out / "manifest.json").read_text())
            self.assertEqual(set(manifest["icons"]), set(gen.ICONS))
            for icon_id, info in manifest["icons"].items():
                self.assertTrue((out / info["file"]).is_file(), icon_id)
                self.assertEqual(info["name"], gen.ICONS[icon_id][0])

    def test_shell_and_build_wiring_and_version(self):
        shell = SHELL.read_text()
        for marker in ("ICON_DIR", "CAO_ICON_DIR", "_icon_image",
                       "_icon_label", "_app_header", "_file_tree",
                       "_file_icon_id", '"def-" + key',
                       "/usr/share/cao/icons"):
            self.assertIn(marker, shell, marker)
        # Sem emojis no shell (icones sao os PNG exclusivos).
        self.assertFalse([c for c in shell if ord(c) > 0x1F000])
        build = (OS_IMAGE / "build.sh").read_text()
        self.assertIn("make-icons.py", build)
        setup = (OS_IMAGE / "config/chroot-setup.sh").read_text()
        self.assertIn("make-icons.py /usr/share/cao/icons", setup)
        self.assertIn("hicolor/256x256/apps", setup)
        manifest = json.loads((OS_IMAGE / "VERSION.json").read_text())
        self.assertEqual((manifest["version"], manifest["build"]),
                         ("27.12.5", 74))
        self.assertIn("Fase 30", manifest["description"])


FAKE_BLUETOOTHCTL = r"""#!/usr/bin/env python3
import os, sys
log = os.environ.get("FAKE_LOG")
if log:
    open(log, "a").write("bluetoothctl " + " ".join(sys.argv[1:]) + "\n")
args = sys.argv[1:]
if args[:1] == ["--timeout"]:
    args = args[2:]
cmd = args[0] if args else ""
if os.environ.get("FAKE_BT_NO_ADAPTER") and cmd in (
        "show", "devices", "scan", "pair", "connect"):
    print("No default controller available")
    sys.exit(0)
MAC = "AA:BB:CC:DD:EE:FF"
if cmd == "show":
    print("Controller 11:22:33:44:55:66 (public)")
    print("\tName: cao-os")
    print("\tPowered: yes")
    print("\tDiscovering: no")
elif cmd == "devices":
    kind = args[1] if len(args) > 1 else ""
    if kind == "Connected":
        print(f"Device {MAC} Auscultadores C_A")
    else:
        print(f"Device {MAC} Auscultadores C_A")
        print("Device 10:20:30:40:50:60 Altifalante Sala")
elif cmd == "paired-devices":
    print(f"Device {MAC} Auscultadores C_A")
elif cmd == "scan":
    print("Discovery started")
    print(f"[NEW] Device {MAC} Auscultadores C_A")
elif cmd == "pair":
    print("Pairing successful")
elif cmd == "trust":
    print(f"Changing {args[1]} trust succeeded")
elif cmd == "connect":
    print("Connection successful")
elif cmd == "disconnect":
    print("Successful disconnected")
elif cmd == "remove":
    print("Device has been removed")
elif cmd == "power":
    print(f"Changing power {args[1]} succeeded")
elif cmd == "info":
    print(f"Device {args[1]} (public)")
    print("\tName: Auscultadores C_A")
    print("\tPaired: yes")
    print("\tConnected: yes")
    print("\tTrusted: yes")
"""

FAKE_PACTL = r"""#!/usr/bin/env python3
import os, sys
log = os.environ.get("FAKE_LOG")
if log:
    open(log, "a").write("pactl " + " ".join(sys.argv[1:]) + "\n")
args = sys.argv[1:]
if args == ["list", "short", "sinks"]:
    print("41\talsa_output.pci.analog-stereo\tmodule-alsa-card.c")
    print("42\tbluez_output.AA_BB_CC_DD_EE_FF.1\tmodule-bluez5-device.c")
elif args == ["list", "short", "sink-inputs"]:
    print("7\t42\t55\tprotocol-native.c")
"""

FAKE_XRANDR = r"""#!/usr/bin/env python3
import os, sys
log = os.environ.get("FAKE_LOG")
if log:
    open(log, "a").write("xrandr " + " ".join(sys.argv[1:]) + "\n")
if sys.argv[1:]:
    sys.exit(0)
print("Screen 0: minimum 320 x 200, current 3840 x 1080, "
      "maximum 16384 x 16384")
print("eDP-1 connected primary 1920x1080+0+0 (normal) 344mm x 194mm")
print("   1920x1080     60.00*+  59.94")
print("   1366x768      60.00")
if not os.environ.get("FAKE_XRANDR_ONE"):
    print("HDMI-1 connected 1920x1080+1920+0 (normal) 527mm x 296mm")
    print("   1920x1080     60.00*+")
    print("   1280x720      60.00")
print("DP-1 disconnected (normal)")
"""


class Phase18BluetoothEcraTests(unittest.TestCase):
    """Bluetooth/audio + segundo monitor + luz noturna (fakes)."""

    BIN = OS_IMAGE / "config/rootfs-overlay/usr/local/bin"
    MAC = "AA:BB:CC:DD:EE:FF"

    def _fake_bin(self, tmp):
        import os
        import stat
        bindir = Path(tmp) / "bin"
        bindir.mkdir()
        for name, body in (("bluetoothctl", FAKE_BLUETOOTHCTL),
                           ("pactl", FAKE_PACTL),
                           ("xrandr", FAKE_XRANDR)):
            path = bindir / name
            path.write_text(body)
            path.chmod(path.stat().st_mode | stat.S_IEXEC)
        return {"PATH": str(bindir) + os.pathsep + "/usr/bin:/bin",
                "FAKE_LOG": str(Path(tmp) / "fake.log")}

    def _run(self, cli, args, env, stdin=""):
        import os
        import subprocess
        import sys
        full = dict(os.environ)
        full.update(env)
        return subprocess.run(
            [sys.executable, str(self.BIN / cli)] + args,
            capture_output=True, text=True, env=full, input=stdin)

    def test_phase18_markers_packages_version(self):
        shell = SHELL.read_text()
        for marker in ("show_bluetooth", "cao-bluetooth",
                       "Ligar + áudio", "Usar como áudio",
                       "show_ecra", "cao-ecra", "Espelhar",
                       "Estender", "Só principal", "Luz noturna",
                       "Agendar horário", "noite\", \"aplicar\"",
                       "flip_noite"):
            self.assertIn(marker, shell, marker)
        for cli, markers in (
                ("cao-bluetooth",
                 ("bluetoothctl", "procurar", "emparelhar", "ligar",
                  "esquecer", "adaptador", "audio", "bluez_output",
                  "set-default-sink", "Sem adaptador")),
                ("cao-ecra",
                 ("xrandr", "espelhar", "estender", "so-principal",
                  "--same-as", "--right-of", "--gamma", "xgamma",
                  "kelvin_gamma", "agendar", "aplicar",
                  "ecra.json"))):
            text = (self.BIN / cli).read_text()
            for marker in markers:
                self.assertIn(marker, text, f"{cli}: {marker}")
        packages = (OS_IMAGE / "config/packages.txt").read_text()
        for pkg in ("bluez", "libspa-0.2-bluetooth",
                    "pulseaudio-utils", "x11-xserver-utils"):
            self.assertIn(pkg, packages)
        setup = (OS_IMAGE / "config/chroot-setup.sh").read_text()
        for marker in ("cao-bluetooth", "cao-ecra",
                       "bluetooth.service", "usermod -aG bluetooth"):
            self.assertIn(marker, setup)
        manifest = json.loads((OS_IMAGE / "VERSION.json").read_text())
        self.assertEqual((manifest["version"], manifest["build"]),
                         ("27.12.5", 74))
        self.assertIn("desenho", manifest["description"])
        self.assertIn("tradutor", manifest["description"])

    def test_bluetooth_no_adapter_honest(self):
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            # Sem bluetoothctl no PATH.
            res = self._run("cao-bluetooth", ["estado"],
                            {"PATH": "/nonexistent"})
            self.assertEqual(res.returncode, 1)
            self.assertIn("sem adaptador", res.stdout)
            self.assertIn("bluez", res.stdout)
            # Com bluetoothctl mas sem controlador.
            env = self._fake_bin(tmp)
            env["FAKE_BT_NO_ADAPTER"] = "1"
            res = self._run("cao-bluetooth", ["estado"], env)
            self.assertEqual(res.returncode, 1)
            self.assertIn("Sem adaptador Bluetooth detetado",
                          res.stdout)
            res = self._run("cao-bluetooth",
                            ["ligar", self.MAC], env)
            self.assertEqual(res.returncode, 1)
            self.assertNotIn("Ligado:", res.stdout)

    def test_bluetooth_flow_and_audio(self):
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            env = self._fake_bin(tmp)
            res = self._run("cao-bluetooth", ["estado"], env)
            self.assertEqual(res.returncode, 0, res.stdout)
            self.assertIn("ligado", res.stdout)
            self.assertIn(self.MAC, res.stdout)  # ligado + audio
            res = self._run("cao-bluetooth", ["procurar", "2"], env)
            self.assertEqual(res.returncode, 0, res.stdout)
            self.assertIn("Auscultadores C_A", res.stdout)
            res = self._run("cao-bluetooth", ["listar", "todos"], env)
            self.assertIn("emparelhado,ligado", res.stdout)
            self.assertIn("Altifalante Sala", res.stdout)
            res = self._run("cao-bluetooth",
                            ["emparelhar", self.MAC.lower()], env)
            self.assertEqual(res.returncode, 0, res.stdout)
            self.assertIn("Emparelhado", res.stdout)
            self.assertIn("Confiado", res.stdout)
            res = self._run("cao-bluetooth",
                            ["ligar", self.MAC, "--audio"], env)
            self.assertEqual(res.returncode, 0, res.stdout)
            self.assertIn("Saida de som: Bluetooth", res.stdout)
            log = Path(env["FAKE_LOG"]).read_text()
            self.assertIn("bluetoothctl connect " + self.MAC, log)
            self.assertIn("pactl set-default-sink "
                          "bluez_output.AA_BB_CC_DD_EE_FF.1", log)
            self.assertIn("pactl move-sink-input 7", log)
            res = self._run("cao-bluetooth", ["audio"], env)
            self.assertIn(self.MAC, res.stdout)
            # MAC invalido e esquecer com/sem confirmacao.
            res = self._run("cao-bluetooth", ["ligar", "xyz"], env)
            self.assertEqual(res.returncode, 2)
            res = self._run("cao-bluetooth",
                            ["esquecer", self.MAC], env)
            self.assertIn("Cancelado", res.stdout)
            self.assertNotIn("remove " + self.MAC,
                             Path(env["FAKE_LOG"]).read_text())
            res = self._run("cao-bluetooth",
                            ["esquecer", self.MAC, "--confirmar"],
                            env)
            self.assertEqual(res.returncode, 0, res.stdout)
            self.assertIn("Esquecido", res.stdout)
            res = self._run("cao-bluetooth",
                            ["adaptador", "desligar"], env)
            self.assertIn("desligado", res.stdout)
            res = self._run("cao-bluetooth", ["procurar", "99"], env)
            self.assertEqual(res.returncode, 2)

    def test_ecra_monitors_arrange_and_modes(self):
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            env = self._fake_bin(tmp)
            env["CAO_ECRA_CONFIG"] = tmp + "/ecra.json"
            res = self._run("cao-ecra", ["monitores"], env)
            self.assertEqual(res.returncode, 0, res.stdout)
            self.assertIn("Monitores ligados: 2", res.stdout)
            self.assertIn("eDP-1\tligado\tprincipal", res.stdout)
            self.assertIn("HDMI-1\tligado", res.stdout)
            self.assertIn("DP-1\tdesligado", res.stdout)
            # Dry-run mostra sem executar nem guardar.
            res = self._run("cao-ecra", ["espelhar", "--dry-run"],
                            env)
            self.assertIn("--same-as eDP-1", res.stdout)
            self.assertIn("dry-run", res.stdout)
            self.assertFalse(Path(tmp, "ecra.json").exists())
            log_before = Path(env["FAKE_LOG"]).read_text()
            self.assertNotIn("--same-as", log_before)
            res = self._run("cao-ecra", ["espelhar"], env)
            self.assertEqual(res.returncode, 0, res.stdout)
            self.assertIn("A espelhar", res.stdout)
            cfg = json.loads(Path(tmp, "ecra.json").read_text())
            self.assertEqual(cfg["arranjo"], "espelhar")
            self.assertEqual(cfg["secundario"], "HDMI-1")
            res = self._run("cao-ecra",
                            ["estender", "--lado", "esquerda"], env)
            self.assertIn("--left-of eDP-1", res.stdout)
            cfg = json.loads(Path(tmp, "ecra.json").read_text())
            self.assertEqual((cfg["arranjo"], cfg["lado"]),
                             ("estender", "esquerda"))
            res = self._run("cao-ecra", ["so-principal"], env)
            self.assertIn("--output HDMI-1 --off", res.stdout)
            res = self._run("cao-ecra",
                            ["modo", "HDMI-1", "1280x720"], env)
            self.assertEqual(res.returncode, 0, res.stdout)
            res = self._run("cao-ecra",
                            ["modo", "HDMI-1", "800x600"], env)
            self.assertEqual(res.returncode, 1)
            self.assertIn("nao anuncia", res.stdout)
            res = self._run("cao-ecra",
                            ["espelhar", "eDP-1", "DP-1"], env)
            self.assertEqual(res.returncode, 1)
            # Um so monitor: honesto, nao inventa o segundo.
            env["FAKE_XRANDR_ONE"] = "1"
            res = self._run("cao-ecra", ["estender"], env)
            self.assertEqual(res.returncode, 1)
            self.assertIn("So ha 1 monitor", res.stdout)
            self.assertIn("nao invento ecras", res.stdout)

    def test_ecra_night_light_gamma_and_schedule(self):
        import datetime
        import tempfile
        from importlib.machinery import SourceFileLoader
        import importlib.util
        spec = importlib.util.spec_from_loader(
            "cao_ecra", SourceFileLoader(
                "cao_ecra", str(self.BIN / "cao-ecra")))
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        warm = module.kelvin_gamma(2700)
        neutral = module.kelvin_gamma(6500)
        self.assertEqual(warm[0], 1.0)
        self.assertLess(warm[2], 0.55)          # azul bem reduzido
        self.assertGreater(neutral[2], 0.95)    # ~neutro
        self.assertLess(module.kelvin_gamma(1800)[2], warm[2])
        night = {"inicio": "21:00", "fim": "07:00"}
        self.assertTrue(module.in_schedule(
            night, datetime.datetime(2026, 12, 17, 23, 30)))
        self.assertTrue(module.in_schedule(
            night, datetime.datetime(2026, 12, 17, 6, 59)))
        self.assertFalse(module.in_schedule(
            night, datetime.datetime(2026, 12, 17, 12, 0)))
        self.assertFalse(module.in_schedule(
            night, datetime.datetime(2026, 12, 17, 7, 0)))
        outs = module.parse_xrandr(
            "eDP-1 connected primary 1920x1080+0+0 (normal)\n"
            "   1920x1080 60.00*+\nHDMI-1 disconnected (normal)\n")
        self.assertEqual([o["nome"] for o in outs],
                         ["eDP-1", "HDMI-1"])
        self.assertTrue(outs[0]["principal"])
        self.assertEqual(outs[0]["preferido"], "1920x1080")
        self.assertFalse(outs[1]["ligado"])

        with tempfile.TemporaryDirectory() as tmp:
            env = self._fake_bin(tmp)
            env["CAO_ECRA_CONFIG"] = tmp + "/ecra.json"
            res = self._run("cao-ecra", ["noite", "estado"], env)
            self.assertIn("desligada", res.stdout)
            res = self._run("cao-ecra", ["noite", "ligar", "2700"],
                            env)
            self.assertEqual(res.returncode, 0, res.stdout)
            self.assertIn("LIGADA", res.stdout)
            log = Path(env["FAKE_LOG"]).read_text()
            self.assertIn("--output eDP-1 --gamma 1.000:", log)
            self.assertIn("--output HDMI-1 --gamma", log)
            cfg = json.loads(Path(tmp, "ecra.json").read_text())
            self.assertEqual(cfg["noite"]["temperatura"], 2700)
            self.assertTrue(cfg["noite"]["ligado"])
            res = self._run("cao-ecra",
                            ["noite", "agendar", "21:00", "07:00"],
                            env)
            self.assertEqual(res.returncode, 0, res.stdout)
            self.assertIn("automatico 21:00-07:00", res.stdout)
            cfg = json.loads(Path(tmp, "ecra.json").read_text())
            self.assertEqual(cfg["noite"]["modo"], "auto")
            res = self._run("cao-ecra", ["noite", "aplicar"], env)
            self.assertEqual(res.returncode, 0, res.stdout)
            res = self._run("cao-ecra", ["noite", "desligar"], env)
            self.assertIn("desligada", res.stdout)
            log = Path(env["FAKE_LOG"]).read_text()
            self.assertIn("--gamma 1.000:1.000:1.000", log)
            for bad in (["noite", "ligar", "900"],
                        ["noite", "ligar", "quente"],
                        ["noite", "agendar", "25:00", "07:00"],
                        ["noite", "agendar", "21:00", "21:00"]):
                res = self._run("cao-ecra", bad, env)
                self.assertEqual(res.returncode, 2, bad)

FAKE_ESPEAK = """#!/usr/bin/env python3
import os, sys
with open(os.environ["FAKE_LOG"], "a") as f:
    f.write("espeak-ng " + " ".join(sys.argv[1:]) + "\\n")
"""


class Phase19AcessibilidadeParentalEditorTests(unittest.TestCase):
    """Lupa/leitor (espeak-ng opcional) + parental + editor."""

    BIN = OS_IMAGE / "config/rootfs-overlay/usr/local/bin"

    def _run(self, cli, args, env, stdin=""):
        import os
        import subprocess
        import sys
        full = dict(os.environ)
        full.update(env)
        return subprocess.run(
            [sys.executable, str(self.BIN / cli)] + args,
            capture_output=True, text=True, env=full, input=stdin)

    def test_phase19_markers_packages_version(self):
        shell = SHELL.read_text()
        for marker in ("_toggle_lupa", "_lupa_update", "ImageGrab",
                       "Control-Alt-z", "Control-Alt-v", "_speak",
                       "show_acessibilidade", "Lupa (ampliar",
                       "Leitor de ecrã (básico)", "Testar voz",
                       "show_parental", "Controlos parentais",
                       "_parental_check", "_parental_lock",
                       "_parental_tick", "apps_permitidas",
                       "app_editor", "Editor de captura",
                       "_editor_blur", "_editor_annotate",
                       "Desfocar", "Guardar cópia"):
            self.assertIn(marker, shell, marker)
        for cli, markers in (
                ("cao-acessibilidade",
                 ("espeak-ng", "lupa", "leitor", "falar",
                  "NAO instalado", "Orca")),
                ("cao-parental",
                 ("pin_hash", "pbkdf2", "limite", "horario",
                  "apps_permitidas", "tempo-extra", "verificar",
                  "desbloqueio_ate")),
                ("cao-captura",
                 ("cortar", "desfocar", "anotar", "GaussianBlur",
                  "-editada", "--confirmar"))):
            text = (self.BIN / cli).read_text()
            for marker in markers:
                self.assertIn(marker, text, f"{cli}: {marker}")
        packages = (OS_IMAGE / "config/packages.txt").read_text()
        self.assertIn("espeak-ng", packages)
        setup = (OS_IMAGE / "config/chroot-setup.sh").read_text()
        for marker in ("cao-acessibilidade", "cao-parental",
                       "cao-captura"):
            self.assertIn(marker, setup)
        manifest = json.loads((OS_IMAGE / "VERSION.json").read_text())
        self.assertEqual((manifest["version"], manifest["build"]),
                         ("27.12.5", 74))
        self.assertIn("Fase 30", manifest["description"])
        self.assertIn("cartoes", manifest["description"])

    def test_acessibilidade_lupa_leitor_and_optional_espeak(self):
        import stat
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            env = {"CAO_ACESSIBILIDADE_CONFIG": tmp + "/a.json",
                   "PATH": "/nonexistent"}
            res = self._run("cao-acessibilidade", ["estado"], env)
            self.assertIn("espeak-ng NAO instalado", res.stdout)
            # Sem motor: falar recusa honestamente.
            res = self._run("cao-acessibilidade",
                            ["falar", "ola"], env)
            self.assertEqual(res.returncode, 1)
            self.assertIn("Nada foi lido", res.stdout)
            res = self._run("cao-acessibilidade",
                            ["falar", "--dry-run", "ola"], env)
            self.assertEqual(res.returncode, 0)
            self.assertIn("dry-run", res.stdout)
            res = self._run("cao-acessibilidade",
                            ["lupa", "ligar"], env)
            self.assertIn("Lupa LIGADA", res.stdout)
            res = self._run("cao-acessibilidade",
                            ["lupa", "zoom", "2.5"], env)
            self.assertIn("2.5x", res.stdout)
            for bad in (["lupa", "zoom", "9"],
                        ["lupa", "zoom", "abc"],
                        ["leitor", "velocidade", "999"],
                        ["leitor", "voz", "pt;rm"]):
                self.assertEqual(
                    self._run("cao-acessibilidade", bad,
                              env).returncode, 2, bad)
            res = self._run("cao-acessibilidade",
                            ["leitor", "ligar"], env)
            self.assertIn("fica mudo", res.stdout)
            cfg = json.loads(Path(tmp, "a.json").read_text())
            self.assertTrue(cfg["lupa"]["ligada"])
            self.assertEqual(cfg["lupa"]["zoom"], 2.5)
            self.assertTrue(cfg["leitor"]["ligado"])
            # Com espeak-ng falso: fala de verdade (args certos).
            bindir = Path(tmp) / "bin"
            bindir.mkdir()
            fake = bindir / "espeak-ng"
            fake.write_text(FAKE_ESPEAK)
            fake.chmod(fake.stat().st_mode | stat.S_IEXEC)
            env["PATH"] = str(bindir) + ":/usr/bin:/bin"
            env["FAKE_LOG"] = tmp + "/fake.log"
            res = self._run("cao-acessibilidade",
                            ["falar", "ola", "mundo"], env)
            self.assertEqual(res.returncode, 0, res.stdout)
            self.assertIn("Lido em voz alta: ola mundo", res.stdout)
            log = Path(env["FAKE_LOG"]).read_text()
            self.assertIn("espeak-ng -v pt -s 160 ola mundo", log)
            res = self._run("cao-acessibilidade", ["estado"], env)
            self.assertIn("espeak-ng instalado", res.stdout)

    def test_parental_pin_gate_limits_allowlist_window(self):
        import datetime
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            env = {"CAO_PARENTAL_CONFIG": tmp + "/p.json"}
            # Ligar sem PIN: recusado.
            res = self._run("cao-parental", ["ligar", "--pin-stdin"],
                            env, "1234\n")
            self.assertEqual(res.returncode, 1)
            self.assertIn("definir-pin", res.stdout)
            res = self._run("cao-parental",
                            ["definir-pin", "--pin-stdin"], env,
                            "1234\n")
            self.assertEqual(res.returncode, 0, res.stdout)
            raw = Path(tmp, "p.json").read_text()
            self.assertNotIn('"1234"', raw)  # so hash
            self.assertEqual(
                oct(Path(tmp, "p.json").stat().st_mode)[-3:], "600")
            # PIN errado nao muda nada.
            res = self._run("cao-parental", ["ligar", "--pin-stdin"],
                            env, "9999\n")
            self.assertEqual(res.returncode, 1)
            self.assertIn("PIN errado", res.stdout)
            res = self._run("cao-parental", ["estado"], env)
            self.assertIn("desligados", res.stdout)
            for args in (["ligar"], ["limite", "60"],
                         ["apps", "permitir", "notas",
                          "calculadora"]):
                res = self._run("cao-parental",
                                args + ["--pin-stdin"], env, "1234\n")
                self.assertEqual(res.returncode, 0,
                                 args + [res.stdout])
            res = self._run("cao-parental", ["verificar", "notas"],
                            env)
            self.assertEqual(res.returncode, 0)
            res = self._run("cao-parental", ["verificar", "chrome"],
                            env)
            self.assertEqual(res.returncode, 3)
            self.assertIn("lista de apps permitidas", res.stdout)
            # Definicoes sempre acessivel (PIN la dentro).
            res = self._run("cao-parental",
                            ["verificar", "definicoes"], env)
            self.assertEqual(res.returncode, 0)
            # Limite esgotado bloqueia; tempo-extra (PIN) liberta.
            cfg = json.loads(Path(tmp, "p.json").read_text())
            hoje = datetime.date.today().isoformat()
            cfg["uso"][hoje] = 61 * 60
            Path(tmp, "p.json").write_text(json.dumps(cfg))
            res = self._run("cao-parental", ["verificar"], env)
            self.assertEqual(res.returncode, 3)
            self.assertIn("esgotado", res.stdout)
            res = self._run("cao-parental",
                            ["tempo-extra", "15", "--pin-stdin"],
                            env, "1234\n")
            self.assertEqual(res.returncode, 0)
            res = self._run("cao-parental", ["verificar"], env)
            self.assertEqual(res.returncode, 0, res.stdout)
            # Horario: janela que nao inclui agora bloqueia.
            agora = datetime.datetime.now()
            ini = (agora + datetime.timedelta(hours=2)).strftime(
                "%H:%M")
            fim = (agora + datetime.timedelta(hours=3)).strftime(
                "%H:%M")
            if ini < fim:  # sem cruzar meia-noite neste teste
                res = self._run("cao-parental",
                                ["horario", ini, fim,
                                 "--pin-stdin"], env, "1234\n")
                self.assertEqual(res.returncode, 0, res.stdout)
                res = self._run("cao-parental", ["verificar"], env)
                self.assertEqual(res.returncode, 3)
                self.assertIn("fora do horario", res.stdout)
            for bad, stdin in ((["limite", "5"], "1234\n"),
                               (["horario", "25:00", "26:00"],
                                "1234\n"),
                               (["definir-pin"], "1234\n12\n")):
                res = self._run("cao-parental",
                                bad + ["--pin-stdin"], env, stdin)
                self.assertEqual(res.returncode, 2,
                                 bad + [res.stdout])
            # Trocar PIN exige o atual.
            res = self._run("cao-parental",
                            ["definir-pin", "--pin-stdin"], env,
                            "1234\n5678\n")
            self.assertEqual(res.returncode, 0, res.stdout)
            res = self._run("cao-parental",
                            ["desligar", "--pin-stdin"], env,
                            "1234\n")
            self.assertEqual(res.returncode, 1)
            res = self._run("cao-parental",
                            ["desligar", "--pin-stdin"], env,
                            "5678\n")
            self.assertEqual(res.returncode, 0)

    def test_captura_editor_crop_blur_annotate(self):
        import tempfile
        from PIL import Image, ImageDraw
        with tempfile.TemporaryDirectory() as tmp:
            env = {"CAO_CAPTURA_PASTA": tmp}
            src = Path(tmp) / "Captura-teste.png"
            img = Image.new("RGB", (400, 300), (30, 30, 60))
            draw = ImageDraw.Draw(img)
            draw.rectangle([50, 50, 200, 120], fill=(255, 0, 0))
            draw.text((60, 70), "SEGREDO", fill="white")
            img.save(src)
            original = src.read_bytes()
            res = self._run("cao-captura", ["ultima"], env)
            self.assertIn("Captura-teste.png", res.stdout)
            # Desfocar: copia -editada, zona muda, original intacto.
            res = self._run("cao-captura",
                            ["desfocar", str(src), "--caixa",
                             "40,40,180,100"], env)
            self.assertEqual(res.returncode, 0, res.stdout)
            edited = Path(tmp) / "Captura-teste-editada.png"
            self.assertTrue(edited.is_file())
            self.assertEqual(src.read_bytes(), original)
            before = Image.open(src).crop((50, 50, 200, 120))
            after = Image.open(edited).crop((50, 50, 200, 120))
            self.assertNotEqual(before.tobytes(), after.tobytes())
            # Cortar + anotar para saidas proprias.
            out = Path(tmp) / "corte.png"
            res = self._run("cao-captura",
                            ["cortar", str(src), "--caixa",
                             "0,0,200,150", "--saida", str(out)],
                            env)
            self.assertEqual(res.returncode, 0, res.stdout)
            self.assertEqual(Image.open(out).size, (200, 150))
            out2 = Path(tmp) / "anotada.png"
            res = self._run("cao-captura",
                            ["anotar", str(src), "--texto",
                             "olha aqui", "--pos", "20,220",
                             "--seta", "100,210,150,130",
                             "--retangulo", "40,40,180,100",
                             "--saida", str(out2)], env)
            self.assertEqual(res.returncode, 0, res.stdout)
            self.assertNotEqual(Image.open(out2).tobytes(),
                                Image.open(src).tobytes())
            # Substituir sem confirmar: recusado.
            res = self._run("cao-captura",
                            ["cortar", str(src), "--caixa",
                             "0,0,10,10", "--substituir"], env)
            self.assertEqual(res.returncode, 1)
            self.assertEqual(src.read_bytes(), original)
            for bad in (["cortar", str(src), "--caixa", "0,0,0,10"],
                        ["desfocar", str(src), "--caixa", "x"],
                        ["anotar", str(src)],
                        ["cortar", tmp + "/nao-existe.png",
                         "--caixa", "0,0,10,10"]):
                res = self._run("cao-captura", bad, env)
                self.assertIn(res.returncode, (1, 2), bad)
            # Funcoes puras: caixa recortada aos limites.
            from importlib.machinery import SourceFileLoader
            import importlib.util
            spec = importlib.util.spec_from_loader(
                "cao_captura", SourceFileLoader(
                    "cao_captura", str(self.BIN / "cao-captura")))
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
            self.assertEqual(module.parse_box("-5,-5,50,50",
                                              (400, 300)),
                             (0, 0, 45, 45))
            self.assertIsNone(module.parse_box("1,2,0,4",
                                               (400, 300)))


FAKE_UFW = r"""#!/usr/bin/env python3
import os, sys
log = os.environ.get("FAKE_LOG")
if log:
    open(log, "a").write("ufw " + " ".join(sys.argv[1:]) + "\n")
state_path = os.environ["FAKE_UFW_STATE"]
try:
    lines = open(state_path).read().splitlines()
except OSError:
    lines = ["inactive", "deny incoming"]
active = lines[0] == "active"
rules = lines[2:] if len(lines) > 2 else []
args = sys.argv[1:]
def save():
    open(state_path, "w").write(
        ("active" if active else "inactive") + "\n"
        + lines[1] + "\n" + "\n".join(rules) + ("\n" if rules else ""))
if args[:1] == ["status"]:
    print("Status: " + ("active" if active else "inactive"))
    if "verbose" in args:
        print("Logging: on (low)")
        print("Default: " + lines[1].split()[0]
              + " (incoming), allow (outgoing), disabled (routed)")
        print("New profiles: skip")
    if rules:
        print("")
        print("     To                         Action      From")
        print("     --                         ------      ----")
        for i, rule in enumerate(rules, 1):
            destino, acao = rule.split(" ")
            if "numbered" in args:
                print(f"[ {i}] {destino:<28} {acao} IN       Anywhere")
            else:
                print(f"{destino:<28} {acao} IN       Anywhere")
elif args == ["--force", "enable"]:
    active = True; save()
    print("Firewall is active and enabled on system startup")
elif args == ["--force", "disable"]:
    active = False; save()
    print("Firewall stopped and disabled on system startup")
elif len(args) == 2 and args[0] in ("allow", "deny"):
    rules.append(args[1] + " " + args[0].upper()); save()
    print("Rule added")
elif args[:2] == ["--force", "delete"]:
    del rules[int(args[2]) - 1]; save()
    print("Rule deleted")
elif args[:1] == ["default"]:
    lines[1] = args[1] + " " + args[2]; save()
    print("Default " + args[2] + " policy changed to '" + args[1] + "'")
else:
    print("ERROR: unknown", args); sys.exit(1)
"""

FAKE_WG = r"""#!/usr/bin/env python3
import os, sys, time
log = os.environ.get("FAKE_LOG")
if log:
    open(log, "a").write("wg " + " ".join(sys.argv[1:]) + "\n")
try:
    active = open(os.environ["FAKE_WG_STATE"]).read().split()
except OSError:
    active = []
args = sys.argv[1:]
if args == ["show", "interfaces"]:
    print(" ".join(active))
elif len(args) == 3 and args[0] == "show" and args[1] in active:
    peer = "B" * 43 + "="
    if args[2] == "latest-handshakes":
        print(peer + "\t" + str(int(time.time()) - 42))
    elif args[2] == "transfer":
        print(peer + "\t5242880\t1048576")
    elif args[2] == "endpoints":
        print(peer + "\tvpn.exemplo.pt:51820")
else:
    sys.exit(1)
"""

FAKE_WG_QUICK = r"""#!/usr/bin/env python3
import os, sys
from pathlib import Path
log = os.environ.get("FAKE_LOG")
if log:
    open(log, "a").write("wg-quick " + " ".join(sys.argv[1:]) + "\n")
state = os.environ["FAKE_WG_STATE"]
try:
    active = open(state).read().split()
except OSError:
    active = []
acao, caminho = sys.argv[1], sys.argv[2]
nome = Path(caminho).stem
if acao == "up" and nome not in active:
    active.append(nome)
elif acao == "down" and nome in active:
    active.remove(nome)
open(state, "w").write(" ".join(active))
print(f"[#] wg-quick {acao} {nome}")
"""


class Phase20FirewallVpnDiscoBateriaTests(unittest.TestCase):
    """Fase 20: firewall ufw, VPN WireGuard, disco, bateria."""

    BIN = OS_IMAGE / "config/rootfs-overlay/usr/local/bin"

    def _run(self, cli, args, env=None, stdin=None):
        import os
        import subprocess
        import sys
        full = dict(os.environ)
        full.update(env or {})
        return subprocess.run(
            [sys.executable, str(self.BIN / cli)] + args,
            capture_output=True, text=True, env=full, input=stdin)

    def _fake_bin(self, tmp, fakes):
        import stat
        bindir = Path(tmp) / "bin"
        bindir.mkdir(exist_ok=True)
        for name, content in fakes.items():
            fake = bindir / name
            fake.write_text(content)
            fake.chmod(fake.stat().st_mode | stat.S_IEXEC)
        return str(bindir) + ":/usr/bin:/bin"

    def test_phase20_markers_packages_version(self):
        shell = SHELL.read_text()
        for marker in ("show_firewall", "Firewall e VPN",
                       "cao-firewall", "Ligar firewall",
                       "Importar .conf", "Ligar / desligar VPN",
                       "show_bateria", "Energia e bateria",
                       "cao-bateria", "app_disco",
                       "Analisador de disco", "cao-disco",
                       '"disco"', '"firewall"', '"bateria"',
                       "flip_vpn"):
            self.assertIn(marker, shell, marker)
        for cli, markers in (
                ("cao-firewall",
                 ("ufw", "parse_status", "parse_rules",
                  "parse_porta", "--confirmar", "SSH",
                  "nao ha firewall")),
                ("cao-vpn",
                 ("WireGuard", "parse_config", "wg-quick",
                  "0600", "PreUp", "kill switch",
                  "CAO_VPN_PASTA", "latest-handshakes")),
                ("cao-disco",
                 ("scan", "maiores", "pastas", "nunca apaga",
                  "symlink")),
                ("cao-bateria",
                 ("power_supply", "saude", "cycle_count",
                  "CAO_BATERIA_SYS", "Sem bateria"))):
            text = (self.BIN / cli).read_text()
            for marker in markers:
                self.assertIn(marker, text, f"{cli}: {marker}")
        packages = (OS_IMAGE / "config/packages.txt").read_text()
        for pkg in ("ufw", "wireguard-tools"):
            self.assertIn("\n" + pkg + "\n", packages)
        setup = (OS_IMAGE / "config/chroot-setup.sh").read_text()
        for marker in ("cao-firewall", "cao-vpn", "cao-disco",
                       "cao-bateria", "ufw.service"):
            self.assertIn(marker, setup)
        manifest = json.loads((OS_IMAGE / "VERSION.json").read_text())
        self.assertEqual((manifest["version"], manifest["build"]),
                         ("27.12.5", 74))
        self.assertIn("Fase 30", manifest["description"])
        for palavra in ("desenho", "mapamental",
                        "cartoes", "tradutor"):
            self.assertIn(palavra, manifest["description"])

    def test_firewall_no_ufw_honest_and_fake_flow(self):
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            # Sem ufw no PATH: honesto, nao finge protecao.
            env = {"PATH": "/nonexistent"}
            res = self._run("cao-firewall", ["estado"], env)
            self.assertEqual(res.returncode, 1)
            self.assertIn("nao ha firewall", res.stdout)
            res = self._run("cao-firewall",
                            ["ligar", "--confirmar"], env)
            self.assertEqual(res.returncode, 1)
            # Com ufw falso com estado.
            env = {"PATH": self._fake_bin(tmp, {"ufw": FAKE_UFW}),
                   "FAKE_LOG": tmp + "/fake.log",
                   "FAKE_UFW_STATE": tmp + "/ufw.state",
                   "CAO_FIREWALL_DIRETO": "1"}
            Path(env["FAKE_UFW_STATE"]).write_text(
                "inactive\ndeny incoming\n")
            res = self._run("cao-firewall", ["estado"], env)
            self.assertIn("DESLIGADA", res.stdout)
            self.assertIn("entrada negar", res.stdout)
            # Permitir SSH antes de ligar; regra nao filtra ainda.
            res = self._run("cao-firewall", ["permitir", "ssh"],
                            env)
            self.assertEqual(res.returncode, 0, res.stdout)
            self.assertIn("22/tcp", res.stdout)
            self.assertIn("ainda nao filtra", res.stdout)
            res = self._run("cao-firewall",
                            ["permitir", "8080/udp"], env)
            self.assertEqual(res.returncode, 0, res.stdout)
            res = self._run("cao-firewall", ["listar"], env)
            self.assertIn("1\t22/tcp\tALLOW IN\tAnywhere",
                          res.stdout)
            self.assertIn("2\t8080/udp\tALLOW IN", res.stdout)
            # Ligar sem confirmar e recusar no prompt: nao liga.
            res = self._run("cao-firewall", ["ligar"], env, "n\n")
            self.assertIn("continua desligada", res.stdout)
            res = self._run("cao-firewall",
                            ["ligar", "--confirmar"], env)
            self.assertIn("Firewall LIGADA", res.stdout)
            res = self._run("cao-firewall", ["estado"], env)
            self.assertIn("LIGADA (ufw ativo)", res.stdout)
            self.assertIn("Regras: 2", res.stdout)
            # Apagar regra + politica + desligar.
            res = self._run("cao-firewall",
                            ["apagar", "2", "--confirmar"], env)
            self.assertEqual(res.returncode, 0, res.stdout)
            res = self._run("cao-firewall", ["listar"], env)
            self.assertNotIn("8080", res.stdout)
            res = self._run("cao-firewall",
                            ["predefinido", "saida", "negar",
                             "--confirmar"], env)
            self.assertEqual(res.returncode, 0, res.stdout)
            res = self._run("cao-firewall",
                            ["desligar", "--confirmar"], env)
            self.assertIn("DESLIGADA", res.stdout)
            for bad in (["permitir", "99999"], ["permitir", "abc"],
                        ["permitir", "22/sctp"],
                        ["apagar", "0", "--confirmar"]):
                self.assertEqual(
                    self._run("cao-firewall", bad, env).returncode,
                    2, bad)
            log = Path(env["FAKE_LOG"]).read_text()
            for linha in ("ufw allow 22/tcp",
                          "ufw --force enable",
                          "ufw --force delete 2",
                          "ufw default deny outgoing"):
                self.assertIn(linha, log)
            # Funcoes puras.
            from importlib.machinery import SourceFileLoader
            import importlib.util
            spec = importlib.util.spec_from_loader(
                "cao_firewall", SourceFileLoader(
                    "cao_firewall", str(self.BIN / "cao-firewall")))
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
            self.assertEqual(module.parse_porta("https"),
                             (443, "tcp"))
            self.assertIsNone(module.parse_porta("0"))
            info = module.parse_status(
                "Status: active\nDefault: deny (incoming), "
                "allow (outgoing), disabled (routed)\n"
                "[ 1] 22/tcp ALLOW IN Anywhere\n"
                "[ 2] 80/tcp (v6) ALLOW IN Anywhere (v6)\n")
            self.assertTrue(info["ativo"])
            self.assertEqual(info["entrada"], "deny")
            self.assertEqual(len(info["regras"]), 2)

    def test_vpn_import_toggle_and_key_never_shown(self):
        import tempfile
        privada = "A" * 43 + "="
        publica = "B" * 43 + "="
        conf = ("[Interface]\nPrivateKey = " + privada + "\n"
                "Address = 10.8.0.2/32\nDNS = 10.8.0.1\n\n"
                "[Peer]\nPublicKey = " + publica + "\n"
                "Endpoint = vpn.exemplo.pt:51820\n"
                "AllowedIPs = 0.0.0.0/0, ::/0\n")
        with tempfile.TemporaryDirectory() as tmp:
            pasta = Path(tmp) / "vpn"
            env = {"CAO_VPN_PASTA": str(pasta),
                   "PATH": "/nonexistent"}
            # Sem ferramentas nem configs: honesto.
            res = self._run("cao-vpn", ["estado"], env)
            self.assertEqual(res.returncode, 1)
            self.assertIn("NAO instalado", res.stdout)
            self.assertIn("nao inclui", res.stdout)
            origem = Path(tmp) / "casa.conf"
            origem.write_text(conf)
            res = self._run("cao-vpn", ["importar", str(origem)],
                            env)
            self.assertEqual(res.returncode, 0, res.stdout)
            self.assertNotIn(privada, res.stdout)
            guardada = pasta / "casa.conf"
            self.assertEqual(
                oct(guardada.stat().st_mode)[-3:], "600")
            self.assertEqual(oct(pasta.stat().st_mode)[-3:],
                             "700")
            # Reimportar sem --substituir: recusado.
            res = self._run("cao-vpn", ["importar", str(origem)],
                            env)
            self.assertEqual(res.returncode, 1)
            # Config com PostUp (root!) e config invalida: fora.
            mau = Path(tmp) / "mau.conf"
            mau.write_text(conf.replace(
                "DNS =", "PostUp = echo pwned\nDNS ="))
            res = self._run("cao-vpn", ["importar", str(mau)], env)
            self.assertEqual(res.returncode, 1)
            self.assertIn("como root", res.stdout)
            self.assertFalse((pasta / "mau.conf").exists())
            invalido = Path(tmp) / "x.conf"
            invalido.write_text("[Interface]\nAddress = 10.0.0.2\n")
            res = self._run("cao-vpn",
                            ["importar", str(invalido)], env)
            self.assertEqual(res.returncode, 1)
            # Ligar sem wg-quick: honesto.
            res = self._run("cao-vpn", ["ligar", "casa"], env)
            self.assertEqual(res.returncode, 1)
            self.assertIn("wireguard-tools", res.stdout)
            # Com wg/wg-quick falsos: alternar liga e desliga.
            env.update({
                "PATH": self._fake_bin(
                    tmp, {"wg": FAKE_WG,
                          "wg-quick": FAKE_WG_QUICK}),
                "FAKE_LOG": tmp + "/fake.log",
                "FAKE_WG_STATE": tmp + "/wg.state",
                "CAO_VPN_DIRETO": "1"})
            Path(env["FAKE_WG_STATE"]).write_text("")
            res = self._run("cao-vpn", ["listar"], env)
            self.assertIn("casa\tdesligada\tvpn.exemplo.pt:51820",
                          res.stdout)
            self.assertNotIn(privada, res.stdout)
            res = self._run("cao-vpn", ["alternar"], env)
            self.assertIn("VPN LIGADA: casa", res.stdout)
            res = self._run("cao-vpn", ["estado"], env)
            self.assertIn("casa: LIGADA", res.stdout)
            self.assertIn("Ultimo handshake: ha 42 s", res.stdout)
            self.assertIn("recebido 5.0 MB", res.stdout)
            self.assertNotIn(privada, res.stdout)
            self.assertNotIn(publica, res.stdout)
            # Remover ligada: recusado; alternar desliga.
            res = self._run("cao-vpn",
                            ["remover", "casa", "--confirmar"], env)
            self.assertEqual(res.returncode, 1)
            res = self._run("cao-vpn", ["alternar", "casa"], env)
            self.assertIn("VPN DESLIGADA: casa", res.stdout)
            res = self._run("cao-vpn",
                            ["remover", "casa", "--confirmar"], env)
            self.assertEqual(res.returncode, 0, res.stdout)
            self.assertFalse(guardada.exists())
            for bad in (["ligar", "../etc"], ["ligar", "nao-existe"],
                        ["importar", tmp + "/nada.conf"]):
                self.assertIn(
                    self._run("cao-vpn", bad, env).returncode,
                    (1, 2), bad)

    def test_disco_scan_maiores_and_symlink(self):
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "casa"
            (root / "Videos").mkdir(parents=True)
            (root / "Docs").mkdir()
            (root / "Videos" / "filme.mp4").write_bytes(
                b"x" * 5000)
            (root / "Videos" / "clip.mp4").write_bytes(b"x" * 500)
            (root / "Docs" / "nota.txt").write_bytes(b"x" * 100)
            (root / "solto.bin").write_bytes(b"x" * 2000)
            try:
                (root / "atalho").symlink_to(
                    root / "Videos", target_is_directory=True)
            except OSError:
                pass
            res = self._run("cao-disco", ["estado", str(root)])
            self.assertEqual(res.returncode, 0, res.stdout)
            self.assertIn("Disco de", res.stdout)
            self.assertIn("Videos", res.stdout)
            # Symlink nao e seguido: total = 7600, nao 13100.
            self.assertIn("7.4 KB", res.stdout)
            res = self._run("cao-disco", ["pastas", str(root)])
            linhas = [l.split("\t") for l in
                      res.stdout.splitlines()
                      if not l.startswith("#")]
            self.assertEqual(linhas[0][0], "5500")
            self.assertTrue(linhas[0][1].endswith("Videos"))
            res = self._run("cao-disco",
                            ["maiores", str(root),
                             "--limite", "2"])
            linhas = [l.split("\t") for l in
                      res.stdout.splitlines()
                      if not l.startswith("#")]
            self.assertEqual(len(linhas), 2)
            self.assertTrue(linhas[0][1].endswith("filme.mp4"))
            self.assertTrue(linhas[1][1].endswith("solto.bin"))
            res = self._run("cao-disco", ["estado", tmp + "/nada"])
            self.assertEqual(res.returncode, 1)
            res = self._run("cao-disco",
                            ["maiores", str(root),
                             "--limite", "0"])
            self.assertEqual(res.returncode, 2)
            res = self._run("cao-disco", ["nota"])
            self.assertIn("nunca apaga", res.stdout)

    def test_bateria_health_cycles_and_no_battery(self):
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp) / "power_supply"
            bat = base / "BAT0"
            bat.mkdir(parents=True)
            campos = {
                "type": "Battery", "capacity": "64",
                "status": "Discharging", "cycle_count": "412",
                "manufacturer": "C_A", "model_name": "BAT-TESTE",
                "technology": "Li-ion",
                "voltage_now": "11400000",
                "power_now": "10000000",
                "energy_now": "24320000",
                "energy_full": "38000000",
                "energy_full_design": "50000000",
            }
            for nome, valor in campos.items():
                (bat / nome).write_text(valor + "\n")
            ac = base / "AC"
            ac.mkdir()
            (ac / "type").write_text("Mains\n")
            (ac / "online").write_text("0\n")
            env = {"CAO_BATERIA_SYS": str(base)}
            res = self._run("cao-bateria", ["estado"], env)
            self.assertEqual(res.returncode, 0, res.stdout)
            self.assertIn("Carga: 64% - a descarregar",
                          res.stdout)
            # Saude 38/50 = 76%: desgaste.
            self.assertIn("Saude: 76%", res.stdout)
            self.assertIn("desgaste", res.stdout)
            self.assertIn("38.0 Wh de 50.0 Wh", res.stdout)
            self.assertIn("Ciclos de carga: 412", res.stdout)
            self.assertIn("Autonomia restante", res.stdout)
            self.assertIn("Carregador: desligado", res.stdout)
            res = self._run("cao-bateria", ["saude"], env)
            self.assertIn("BAT0: saude 76%", res.stdout)
            # Sem bateria (desktop/VM): honesto, exit 1.
            vazio = Path(tmp) / "vazio"
            vazio.mkdir()
            res = self._run("cao-bateria", ["estado"],
                            {"CAO_BATERIA_SYS": str(vazio)})
            self.assertEqual(res.returncode, 1)
            self.assertIn("Sem bateria detetada", res.stdout)
            # Bateria sem capacidade de desenho: saude desconhecida.
            bat2 = Path(tmp) / "ps2" / "BAT1"
            bat2.mkdir(parents=True)
            (bat2 / "type").write_text("Battery\n")
            (bat2 / "capacity").write_text("90\n")
            (bat2 / "status").write_text("Full\n")
            res = self._run("cao-bateria", ["saude"],
                            {"CAO_BATERIA_SYS": str(bat2.parent)})
            self.assertIn("desconhecida", res.stdout)


FAKE_TESSERACT = r"""#!/usr/bin/env python3
import os, sys
log = os.environ.get("FAKE_LOG")
if log:
    open(log, "a").write("tesseract " + " ".join(sys.argv[1:]) + "\n")
args = sys.argv[1:]
if args == ["--list-langs"]:
    print("List of available languages in /usr/share/tesseract:")
    print("eng")
    print("osd")
    print("por")
elif args == ["--version"]:
    print("tesseract 5.5.0")
else:
    lingua = args[args.index("-l") + 1] if "-l" in args else "?"
    print(f"Ola do OCR falso em {lingua}")
    print("Segunda linha reconhecida")
"""

FAKE_FFMPEG_VOZ = r"""#!/usr/bin/env python3
import os, signal, sys, time
log = os.environ.get("FAKE_LOG")
if log:
    open(log, "a").write("ffmpeg " + " ".join(sys.argv[1:]) + "\n")
destino = sys.argv[-1]
with open(destino, "wb") as fh:
    fh.write(b"FAKE-M4A" * 64)
parar = []
signal.signal(signal.SIGINT, lambda *a: parar.append(1))
signal.signal(signal.SIGTERM, lambda *a: parar.append(1))
while not parar:
    time.sleep(0.05)
"""

FAKE_FFPROBE = r"""#!/usr/bin/env python3
print("7.4")
"""

FAKE_FFPLAY = r"""#!/usr/bin/env python3
import os, sys
log = os.environ.get("FAKE_LOG")
if log:
    open(log, "a").write("ffplay " + " ".join(sys.argv[1:]) + "\n")
"""


class Phase21PartilhaOcrVozTests(unittest.TestCase):
    """Fase 21: partilha local PIN, OCR tesseract, notas de voz."""

    BIN = OS_IMAGE / "config/rootfs-overlay/usr/local/bin"

    def _run(self, cli, args, env=None, stdin=None):
        import os
        import subprocess
        import sys
        full = dict(os.environ)
        full.update(env or {})
        return subprocess.run(
            [sys.executable, str(self.BIN / cli)] + args,
            capture_output=True, text=True, env=full, input=stdin,
            timeout=60)

    def _fake_bin(self, tmp, fakes):
        import stat
        bindir = Path(tmp) / "bin"
        bindir.mkdir(exist_ok=True)
        for name, content in fakes.items():
            fake = bindir / name
            fake.write_text(content)
            fake.chmod(fake.stat().st_mode | stat.S_IEXEC)
        return str(bindir) + ":/usr/bin:/bin"

    def test_phase21_markers_packages_version_icons(self):
        shell = SHELL.read_text()
        for marker in ("app_partilha", "Partilha local",
                       "cao-partilha", "Começar a partilhar",
                       "Aceitar envios", "app_ocr",
                       "OCR — texto da imagem", "cao-ocr",
                       "Última captura", "app_voz", "Notas de voz",
                       "cao-voz", "Gravar", "Reproduzir",
                       '"partilha"', '"ocr"', '"voz"'):
            self.assertIn(marker, shell, marker)
        for cli, markers in (
                ("cao-partilha",
                 ("ThreadingHTTPServer", "compare_digest",
                  "MAX_TENTATIVAS", "resolver", "0600",
                  "sem encriptacao", "nunca sobrescreve",
                  "CAO_PARTILHA_DIR")),
                ("cao-ocr",
                 ("tesseract", "tesseract-ocr-por", "por",
                  "nao vou inventar texto", "ultima",
                  "CAO_OCR_IMAGENS")),
                ("cao-voz",
                 ("ffmpeg", "arecord", "ffplay", "Notas-de-voz",
                  "sem-gravador", "CAO_VOZ_PASTA",
                  "nao guarda silencio"))):
            text = (self.BIN / cli).read_text()
            for marker in markers:
                self.assertIn(marker, text, f"{cli}: {marker}")
        packages = (OS_IMAGE / "config/packages.txt").read_text()
        for pkg in ("tesseract-ocr", "tesseract-ocr-por",
                    "tesseract-ocr-eng"):
            self.assertIn("\n" + pkg + "\n", packages)
        setup = (OS_IMAGE / "config/chroot-setup.sh").read_text()
        for marker in ("cao-partilha", "cao-ocr", "cao-voz"):
            self.assertIn(marker, setup)
        manifest = json.loads((OS_IMAGE / "VERSION.json").read_text())
        self.assertEqual((manifest["version"], manifest["build"]),
                         ("27.12.5", 74))
        self.assertIn("Fase 30", manifest["description"])
        for palavra in ("desenho", "mapamental",
                        "cartoes", "tradutor"):
            self.assertIn(palavra, manifest["description"])
        from importlib.machinery import SourceFileLoader
        import importlib.util
        spec = importlib.util.spec_from_loader(
            "make_icons21", SourceFileLoader(
                "make_icons21",
                str(OS_IMAGE / "config/make-icons.py")))
        gen = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(gen)
        self.assertEqual(len(gen.ICONS), 96)
        for icon in ("partilha", "ocr", "voz"):
            self.assertIn(icon, gen.ICONS)

    def test_partilha_pin_download_upload_traversal_ratelimit(self):
        import http.cookiejar
        import tempfile
        import urllib.error
        import urllib.parse
        import urllib.request
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp) / "home"
            pasta = home / "Partilha"
            (pasta / "sub").mkdir(parents=True)
            (pasta / "ola.txt").write_text("ola mundo\n")
            (pasta / "sub" / "dentro.txt").write_text("dentro\n")
            (pasta / ".oculto").write_text("segredo\n")
            try:
                (pasta / "atalho").symlink_to(home)
            except OSError:
                pass
            env = {"HOME": str(home),
                   "CAO_PARTILHA_DIR": str(Path(tmp) / "estado")}
            res = self._run("cao-partilha", ["estado"], env)
            self.assertIn("DESLIGADA", res.stdout)
            for bad in (["iniciar", "--pin", "123"],
                        ["iniciar", "--porta", "80"],
                        ["iniciar", "--minutos", "99999"]):
                self.assertEqual(
                    self._run("cao-partilha", bad, env).returncode, 2)
            res = self._run("cao-partilha",
                            ["iniciar", "--porta", "0",
                             "--pin", "123456", "--receber",
                             "--minutos", "5"], env)
            self.assertEqual(res.returncode, 0, res.stdout)
            self.assertIn("PIN: 123456", res.stdout)
            self.assertIn("sem encriptacao", res.stdout)
            try:
                cfg = json.loads(
                    (Path(tmp) / "estado" / "config.json")
                    .read_text())
                self.assertEqual(
                    oct((Path(tmp) / "estado" / "config.json")
                        .stat().st_mode)[-3:], "600")
                base = f"http://127.0.0.1:{cfg['porta']}"
                # Sem PIN (e PIN no URL) nao lista nada.
                corpo = urllib.request.urlopen(
                    base + "/", timeout=5).read().decode()
                self.assertIn("PIN", corpo)
                self.assertNotIn("ola.txt", corpo)
                corpo = urllib.request.urlopen(
                    base + "/?pin=123456", timeout=5).read().decode()
                self.assertNotIn("ola.txt", corpo)
                jar = http.cookiejar.CookieJar()
                opener = urllib.request.build_opener(
                    urllib.request.HTTPCookieProcessor(jar))
                corpo = opener.open(
                    base + "/entrar",
                    urllib.parse.urlencode(
                        {"pin": "000000"}).encode(),
                    timeout=5).read().decode()
                self.assertIn("errado", corpo)
                opener.open(base + "/entrar",
                            urllib.parse.urlencode(
                                {"pin": "123456"}).encode(),
                            timeout=5)
                lista = opener.open(base + "/", timeout=5) \
                    .read().decode()
                self.assertIn("ola.txt", lista)
                self.assertNotIn(".oculto", lista)
                self.assertNotIn("atalho", lista)
                self.assertIn("Enviar um ficheiro", lista)
                dados = opener.open(base + "/ficheiro/ola.txt",
                                    timeout=5).read()
                self.assertEqual(dados, b"ola mundo\n")
                dados = opener.open(
                    base + "/ficheiro/sub/dentro.txt",
                    timeout=5).read()
                self.assertEqual(dados, b"dentro\n")
                for evil in ("/ficheiro/.oculto",
                             "/ficheiro/..%2f..%2fetc%2fpasswd",
                             "/ficheiro/atalho/Partilha/ola.txt"):
                    with self.assertRaises(urllib.error.HTTPError) \
                            as ctx:
                        opener.open(base + evil, timeout=5)
                    self.assertEqual(ctx.exception.code, 404, evil)
                # Upload: nao sobrescreve, nome limpo.
                boundary = "----cao21teste"
                corpo_up = (
                    f"--{boundary}\r\n"
                    'Content-Disposition: form-data; '
                    'name="ficheiro"; filename="../ola.txt"\r\n'
                    "Content-Type: text/plain\r\n\r\n"
                    "versao enviada\r\n"
                    f"--{boundary}--\r\n").encode()
                req = urllib.request.Request(
                    base + "/enviar", data=corpo_up, headers={
                        "Content-Type":
                        f"multipart/form-data; boundary={boundary}"})
                resposta = opener.open(req, timeout=5) \
                    .read().decode()
                self.assertIn("Recebido", resposta)
                self.assertEqual((pasta / "ola.txt").read_text(),
                                 "ola mundo\n")
                self.assertEqual(
                    (pasta / "ola (1).txt").read_text(),
                    "versao enviada")
                res = self._run("cao-partilha", ["registo"], env)
                self.assertIn("descarregou ola.txt", res.stdout)
                self.assertIn("enviou ola (1).txt", res.stdout)
                # Rate limit: 5 errados bloqueiam ate o PIN certo.
                outro = urllib.request.build_opener()
                for _ in range(5):
                    try:
                        outro.open(base + "/entrar",
                                   urllib.parse.urlencode(
                                       {"pin": "999999"}).encode(),
                                   timeout=5)
                    except urllib.error.HTTPError:
                        pass
                with self.assertRaises(urllib.error.HTTPError) \
                        as ctx:
                    outro.open(base + "/entrar",
                               urllib.parse.urlencode(
                                   {"pin": "123456"}).encode(),
                               timeout=5)
                self.assertEqual(ctx.exception.code, 429)
            finally:
                res = self._run("cao-partilha", ["parar"], env)
            self.assertIn("parada", res.stdout)
            res = self._run("cao-partilha", ["estado"], env)
            self.assertIn("DESLIGADA", res.stdout)
            res = self._run("cao-partilha", ["listar"], env)
            self.assertIn("ola.txt", res.stdout)
            self.assertNotIn(".oculto", res.stdout)
            res = self._run("cao-partilha", ["nota"], env)
            self.assertIn("nao HTTPS", res.stdout)
            # Funcoes puras de seguranca.
            from importlib.machinery import SourceFileLoader
            import importlib.util
            spec = importlib.util.spec_from_loader(
                "cao_partilha", SourceFileLoader(
                    "cao_partilha", str(self.BIN / "cao-partilha")))
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
            self.assertIsNone(module.resolver(pasta, "../ola.txt"))
            self.assertIsNone(module.resolver(pasta, ".oculto"))
            self.assertIsNotNone(module.resolver(pasta, "ola.txt"))
            self.assertEqual(
                module.nome_upload_seguro("../../etc/passwd"),
                "passwd")
            self.assertIsNone(module.nome_upload_seguro(".bashrc"))

    def test_ocr_sem_tesseract_e_com_fake_por(self):
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            imagem = Path(tmp) / "captura.png"
            imagem.write_bytes(b"\x89PNG falso")
            # Sem tesseract: honesto, nao inventa texto.
            env = {"PATH": "/nonexistent", "HOME": tmp}
            res = self._run("cao-ocr", ["estado"], env)
            self.assertEqual(res.returncode, 1)
            self.assertIn("nao esta instalado", res.stdout)
            self.assertIn("tesseract-ocr-por", res.stdout)
            res = self._run("cao-ocr", ["ler", str(imagem)], env)
            self.assertEqual(res.returncode, 1)
            # Com tesseract falso (por+eng).
            env = {"PATH": self._fake_bin(
                       tmp, {"tesseract": FAKE_TESSERACT}),
                   "HOME": tmp, "FAKE_LOG": tmp + "/fake.log"}
            res = self._run("cao-ocr", ["estado"], env)
            self.assertEqual(res.returncode, 0, res.stdout)
            self.assertIn("Portugues (por): sim", res.stdout)
            res = self._run("cao-ocr", ["ler", str(imagem)], env)
            self.assertEqual(res.returncode, 0, res.stdout)
            self.assertIn("Ola do OCR falso em por", res.stdout)
            saida = Path(tmp) / "texto.txt"
            res = self._run("cao-ocr",
                            ["ler", str(imagem), "--lingua",
                             "por+eng", "--saida", str(saida)], env)
            self.assertEqual(res.returncode, 0, res.stdout)
            self.assertIn("por+eng", saida.read_text())
            res = self._run("cao-ocr",
                            ["ler", str(imagem), "--saida",
                             str(saida)], env)
            self.assertEqual(res.returncode, 1)  # nao sobrescreve
            res = self._run("cao-ocr",
                            ["ler", str(imagem), "--lingua", "fra"],
                            env)
            self.assertEqual(res.returncode, 1)
            self.assertIn("Lingua nao instalada", res.stdout)
            # Ultima captura em ~/Imagens.
            imagens = Path(tmp) / "Imagens"
            imagens.mkdir()
            (imagens / "velha.png").write_bytes(b"x")
            (imagens / "nova.png").write_bytes(b"y")
            import os
            os.utime(imagens / "velha.png", (1000, 1000))
            res = self._run("cao-ocr", ["ultima"], env)
            self.assertEqual(res.returncode, 0, res.stdout)
            self.assertIn("nova.png", res.stderr)
            for bad, code in ((["ler", tmp + "/nada.png"], 1),
                              (["ler", str(imagem), "--psm", "99"], 2)):
                self.assertEqual(
                    self._run("cao-ocr", bad, env).returncode, code)
            log = Path(env["FAKE_LOG"]).read_text()
            self.assertIn("-l por --psm 6", log)
            res = self._run("cao-ocr", ["nota"], env)
            self.assertIn("manuscrito", res.stdout)

    def test_voz_gravar_listar_reproduzir_apagar(self):
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            pasta = Path(tmp) / "notas"
            env = {"HOME": tmp, "CAO_VOZ_PASTA": str(pasta),
                   "CAO_VOZ_DIR": str(Path(tmp) / "estado"),
                   "PATH": "/nonexistent"}
            # Sem gravador: honesto.
            res = self._run("cao-voz", ["estado"], env)
            self.assertEqual(res.returncode, 1)
            self.assertIn("nenhum", res.stdout)
            res = self._run("cao-voz", ["iniciar"], env)
            self.assertEqual(res.returncode, 1)
            self.assertIn("Sem gravador", res.stdout)
            # Com ffmpeg/ffprobe/ffplay falsos.
            env["PATH"] = self._fake_bin(tmp, {
                "ffmpeg": FAKE_FFMPEG_VOZ,
                "ffprobe": FAKE_FFPROBE,
                "ffplay": FAKE_FFPLAY})
            env["FAKE_LOG"] = tmp + "/fake.log"
            res = self._run("cao-voz", ["estado"], env)
            self.assertEqual(res.returncode, 0, res.stdout)
            self.assertIn("Gravador: ffmpeg", res.stdout)
            self.assertIn("Nao esta a gravar", res.stdout)
            res = self._run("cao-voz",
                            ["iniciar", "--nome", "Ideia gira"], env)
            self.assertEqual(res.returncode, 0, res.stdout)
            self.assertIn("A gravar", res.stdout)
            res = self._run("cao-voz", ["estado"], env)
            self.assertIn("A GRAVAR", res.stdout)
            res = self._run("cao-voz", ["iniciar"], env)
            self.assertEqual(res.returncode, 1)  # ja a gravar
            res = self._run("cao-voz", ["parar"], env)
            self.assertEqual(res.returncode, 0, res.stdout)
            self.assertIn("Nota guardada", res.stdout)
            self.assertIn("ideia-gira-", res.stdout)
            res = self._run("cao-voz", ["gravar", "1",
                                        "--nome", "segunda"], env)
            self.assertEqual(res.returncode, 0, res.stdout)
            res = self._run("cao-voz", ["listar"], env)
            linhas = [l.split("\t") for l in res.stdout.splitlines()
                      if not l.startswith("#")]
            self.assertEqual(len(linhas), 2)
            self.assertEqual(linhas[0][2], "7")  # ffprobe falso
            self.assertTrue(linhas[0][3].endswith(".m4a"))
            res = self._run("cao-voz",
                            ["reproduzir", "1", "--dry-run"], env)
            self.assertEqual(res.returncode, 0, res.stdout)
            self.assertIn("ffplay -nodisp -autoexit", res.stdout)
            res = self._run("cao-voz", ["reproduzir", "1"], env)
            self.assertEqual(res.returncode, 0, res.stdout)
            res = self._run("cao-voz", ["apagar", "1"], env)
            self.assertEqual(res.returncode, 1)  # pede --confirmar
            res = self._run("cao-voz",
                            ["apagar", "1", "--confirmar"], env)
            self.assertEqual(res.returncode, 0, res.stdout)
            res = self._run("cao-voz", ["listar"], env)
            self.assertIn("1 nota(s)", res.stdout)
            for bad, code in ((["reproduzir", "99"], 1),
                              (["gravar", "0"], 2),
                              (["apagar", "nada", "--confirmar"], 1)):
                self.assertEqual(
                    self._run("cao-voz", bad, env).returncode, code)
            log = Path(env["FAKE_LOG"]).read_text()
            self.assertIn("ffmpeg -y -f pulse -i default", log)
            self.assertIn("ffplay", log)
            res = self._run("cao-voz", ["nota"], env)
            self.assertIn("sem nuvem", res.stdout)


class Phase22CalendarioNotasTerminalTouchpadTests(unittest.TestCase):
    """Fase 22: calendario ICS, notas sync, temas, touchpad."""

    BIN = OS_IMAGE / "config/rootfs-overlay/usr/local/bin"

    def _run(self, cli, args, env=None):
        import os
        import subprocess
        import sys
        full = dict(os.environ)
        full.update(env or {})
        return subprocess.run(
            [sys.executable, str(self.BIN / cli)] + args,
            capture_output=True, text=True, env=full, timeout=60)

    def test_phase22_markers_packages_version_icons(self):
        shell = SHELL.read_text()
        for marker in ("app_calendario", "Calendário",
                       "cao-calendario", "Novo evento",
                       "Sincronizar .ics", "cao-notas",
                       "Sincronizar notas", "show_terminal",
                       "Terminal e touchpad", "cao-terminal",
                       "cao-touchpad", "Gestos de três dedos",
                       "_xterm_args", '"calendario"',
                       '"terminal"'):
            self.assertIn(marker, shell, marker)
        for cli, markers in (
                ("cao-calendario",
                 ("BEGIN:VCALENDAR", "RRULE", "sincronizar",
                  "nao se propagam", "CAO_CALENDARIO_DIR",
                  "0600" if False else "0o600")),
                ("cao-notas",
                 ("cao-notas/1", "conflito", "nunca sobrescreve",
                  "sha256", "CAO_NOTAS_PASTA")),
                ("cao-terminal",
                 ("matrix", "xterm", "CAO_TERMINAL_DIR",
                  "nao muda janelas ja abertas")),
                ("cao-touchpad",
                 ("libinput Tapping Enabled", "InputClass",
                  "xinput", "nao sao do", "CAO_TOUCHPAD_DIR"))):
            text = (self.BIN / cli).read_text()
            for marker in markers:
                self.assertIn(marker, text, f"{cli}: {marker}")
        packages = (OS_IMAGE / "config/packages.txt").read_text()
        self.assertIn("\nxinput\n", packages)
        self.assertIn("xserver-xorg-input-libinput", packages)
        setup = (OS_IMAGE / "config/chroot-setup.sh").read_text()
        for marker in ("cao-calendario", "cao-notas",
                       "cao-terminal", "cao-touchpad"):
            self.assertIn(marker, setup)
        manifest = json.loads((OS_IMAGE / "VERSION.json").read_text())
        self.assertEqual((manifest["version"], manifest["build"]),
                         ("27.12.5", 74))
        self.assertIn("Fase 30", manifest["description"])
        for palavra in ("desenho", "mapamental",
                        "cartoes", "tradutor"):
            self.assertIn(palavra, manifest["description"])
        release = (OS_IMAGE / "config/rootfs-overlay/etc/"
                   "cao-os-release").read_text()
        self.assertIn("VERSION=4.0", release)
        self.assertIn("BUILD=42", release)
        from importlib.machinery import SourceFileLoader
        import importlib.util
        spec = importlib.util.spec_from_loader(
            "make_icons22", SourceFileLoader(
                "make_icons22",
                str(OS_IMAGE / "config/make-icons.py")))
        gen = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(gen)
        self.assertEqual(len(gen.ICONS), 96)
        for icon in ("calendario", "def-terminal"):
            self.assertIn(icon, gen.ICONS)

    def test_calendario_ics_roundtrip_sync_conflict(self):
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            env = {"CAO_CALENDARIO_DIR": str(Path(tmp) / "cal")}
            res = self._run("cao-calendario", ["estado"], env)
            self.assertIn("0 evento(s)", res.stdout)
            res = self._run(
                "cao-calendario",
                ["adicionar", "Aula de violino, sala 2",
                 "2026-12-20T10:00", "2026-12-20T11:00",
                 "--local", "Escola; piso 1"], env)
            self.assertEqual(res.returncode, 0, res.stdout)
            res = self._run(
                "cao-calendario",
                ["adicionar", "Férias", "2026-12-24",
                 "--dia-inteiro"], env)
            self.assertEqual(res.returncode, 0, res.stdout)
            for bad in (["adicionar", "X", "20-12-2026"],
                        ["adicionar", "X", "2026-12-20T11:00",
                         "2026-12-20T10:00"],
                        ["apagar", "1"]):
                self.assertEqual(
                    self._run("cao-calendario", bad, env)
                    .returncode, 2, bad)
            ics = Path(tmp) / "sync.ics"
            res = self._run("cao-calendario",
                            ["sincronizar", str(ics)], env)
            self.assertEqual(res.returncode, 0, res.stdout)
            texto = ics.read_text()
            self.assertIn("BEGIN:VCALENDAR", texto)
            self.assertIn("Aula de violino\\, sala 2", texto)
            self.assertIn("DTSTART;VALUE=DATE:20261224", texto)
            # Outro aparelho: importa, junta um evento repetido
            # e um conflito mais recente no mesmo UID.
            env2 = {"CAO_CALENDARIO_DIR": str(Path(tmp) / "cal2")}
            res = self._run("cao-calendario",
                            ["importar", str(ics)], env2)
            self.assertIn("2 novo(s)", res.stdout)
            res = self._run("cao-calendario",
                            ["importar", str(ics)], env2)
            self.assertIn("0 novo(s)", res.stdout)
            extra = Path(tmp) / "extra.ics"
            extra.write_text(
                "BEGIN:VCALENDAR\r\nVERSION:2.0\r\n"
                "BEGIN:VEVENT\r\nUID:treino@x\r\n"
                "DTSTAMP:20261217T100000Z\r\n"
                "DTSTART;TZID=Europe/Lisbon:20261221T180000\r\n"
                "DTEND;TZID=Europe/Lisbon:20261221T190000\r\n"
                "SUMMARY:Treino\r\nRRULE:FREQ=WEEKLY\r\n"
                "END:VEVENT\r\n"
                "BEGIN:VEVENT\r\nUID:mau@x\r\n"
                "DTSTART:isto-nao-e-data\r\nSUMMARY:Mau\r\n"
                "END:VEVENT\r\nEND:VCALENDAR\r\n")
            res = self._run("cao-calendario",
                            ["importar", str(extra)], env2)
            self.assertIn("1 novo(s)", res.stdout)
            self.assertIn("1 ignorado(s)", res.stdout)
            res = self._run("cao-calendario", ["listar"], env2)
            self.assertIn("Treino", res.stdout)
            self.assertIn("repete: RRULE", res.stdout)
            # Sincronizar de volta: uniao chega ao 1o aparelho.
            res = self._run("cao-calendario",
                            ["sincronizar", str(ics)], env2)
            self.assertIn("3 evento(s)", res.stdout)
            res = self._run("cao-calendario",
                            ["sincronizar", str(ics)], env)
            self.assertIn("1 novo(s) do ficheiro", res.stdout)
            res = self._run("cao-calendario", ["listar"], env)
            self.assertEqual(len(res.stdout.splitlines()), 3)
            res = self._run("cao-calendario",
                            ["apagar", "1", "--confirmar"], env)
            self.assertEqual(res.returncode, 0, res.stdout)
            self.assertIn("nao se propaga", res.stdout)
            res = self._run("cao-calendario", ["nota"], env)
            self.assertIn("sem servidor", res.stdout)

    def test_notas_sync_conflict_traversal(self):
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            pasta = Path(tmp) / "Noter"
            pasta.mkdir()
            (pasta / "ideias.txt").write_text("ideia um\n")
            (pasta / "lista.caonote").write_text("comprar cordas\n")
            (pasta / ".oculta.txt").write_text("segredo\n")
            env = {"CAO_NOTAS_PASTA": str(pasta)}
            pacote = Path(tmp) / "notas.caonotas.json"
            res = self._run("cao-notas",
                            ["exportar", str(pacote)], env)
            self.assertIn("Exportadas 2 nota(s)", res.stdout)
            data = json.loads(pacote.read_text())
            self.assertEqual(data["formato"], "cao-notas/1")
            self.assertNotIn("segredo", pacote.read_text())
            # Outro aparelho com conflito + nota nova.
            pasta2 = Path(tmp) / "Noter2"
            pasta2.mkdir()
            (pasta2 / "ideias.txt").write_text("versao local\n")
            env2 = {"CAO_NOTAS_PASTA": str(pasta2)}
            res = self._run("cao-notas",
                            ["importar", str(pacote)], env2)
            self.assertEqual(res.returncode, 0, res.stdout)
            self.assertIn("1 nova(s)", res.stdout)
            self.assertIn("1 conflito(s)", res.stdout)
            self.assertEqual((pasta2 / "ideias.txt").read_text(),
                             "versao local\n")  # nunca sobrescreve
            conflitos = list(pasta2.glob("ideias (conflito *"))
            self.assertEqual(len(conflitos), 1)
            self.assertEqual(conflitos[0].read_text(), "ideia um\n")
            # Pacote malicioso: traversal/oculta/extensao fora.
            mau = Path(tmp) / "mau.caonotas.json"
            mau.write_text(json.dumps({
                "formato": "cao-notas/1", "notas": [
                    {"nome": "../fuga.txt", "conteudo": "x"},
                    {"nome": ".oculta.txt", "conteudo": "x"},
                    {"nome": "script.sh", "conteudo": "x"},
                    {"nome": "boa.txt", "conteudo": "boa\n"}]}))
            res = self._run("cao-notas",
                            ["importar", str(mau)], env2)
            self.assertIn("3 ignorada(s)", res.stdout)
            self.assertTrue((pasta2 / "boa.txt").exists())
            self.assertFalse((Path(tmp) / "fuga.txt").exists())
            self.assertFalse((pasta2 / "script.sh").exists())
            # Sincronizar: uniao volta ao ficheiro.
            res = self._run("cao-notas",
                            ["sincronizar", str(pacote)], env2)
            self.assertEqual(res.returncode, 0, res.stdout)
            nomes = {n["nome"] for n in
                     json.loads(pacote.read_text())["notas"]}
            self.assertIn("boa.txt", nomes)
            self.assertIn("lista.caonote", nomes)
            res = self._run("cao-notas", ["nota"], env)
            self.assertIn("nunca sobrescreve", res.stdout)

    def test_terminal_temas_e_touchpad_xinput_falso(self):
        import stat
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            env = {"CAO_TERMINAL_DIR": str(Path(tmp) / "term")}
            res = self._run("cao-terminal", ["temas"], env)
            self.assertIn("* cao", res.stdout)
            self.assertIn("matrix", res.stdout)
            res = self._run("cao-terminal",
                            ["definir", "matrix",
                             "--tamanho", "14"], env)
            self.assertEqual(res.returncode, 0, res.stdout)
            res = self._run("cao-terminal", ["comando"], env)
            self.assertIn("-bg #000000", res.stdout)
            self.assertIn("-fg #33ff66", res.stdout)
            self.assertIn("-fs 14", res.stdout)
            for bad in (["definir", "inexistente"],
                        ["definir", "cao", "--tamanho", "99"]):
                self.assertEqual(
                    self._run("cao-terminal", bad, env)
                    .returncode, 2)
            cfg = json.loads((Path(tmp) / "term" /
                              "terminal.json").read_text())
            self.assertEqual(cfg["tema"], "matrix")

            # xinput falso com estado (touchpad detetado).
            bindir = Path(tmp) / "bin"
            bindir.mkdir()
            log = Path(tmp) / "xinput.log"
            fake = bindir / "xinput"
            fake.write_text(
                "#!/bin/sh\n"
                f'echo "$@" >> "{log}"\n'
                'if [ "$1" = "list" ]; then\n'
                '  echo "Virtual core pointer"\n'
                '  echo "ELAN Touchpad"\n'
                "fi\n")
            fake.chmod(fake.stat().st_mode | stat.S_IEXEC)
            env = {"CAO_TOUCHPAD_DIR": str(Path(tmp) / "tp"),
                   "PATH": str(bindir) + ":/usr/bin:/bin",
                   "DISPLAY": ":99"}
            res = self._run("cao-touchpad", ["estado"], env)
            self.assertIn("Touchpad detetado: ELAN Touchpad",
                          res.stdout)
            res = self._run("cao-touchpad",
                            ["definir", "scroll-natural",
                             "ligado"], env)
            self.assertEqual(res.returncode, 0, res.stdout)
            res = self._run("cao-touchpad",
                            ["definir", "velocidade", "0.5"], env)
            self.assertEqual(res.returncode, 0, res.stdout)
            res = self._run("cao-touchpad",
                            ["definir", "tres-dedos", "ligado"],
                            env)
            self.assertIn("daemon extra", res.stdout)
            for bad in (["definir", "toque", "talvez"],
                        ["definir", "velocidade", "7"],
                        ["definir", "nada", "ligado"]):
                self.assertEqual(
                    self._run("cao-touchpad", bad, env)
                    .returncode, 2)
            res = self._run("cao-touchpad", ["aplicar"], env)
            self.assertEqual(res.returncode, 0, res.stdout)
            registo = log.read_text()
            self.assertIn(
                "set-prop ELAN Touchpad "
                "libinput Tapping Enabled 1", registo)
            self.assertIn(
                "libinput Natural Scrolling Enabled 1", registo)
            self.assertIn("libinput Accel Speed 0.50", registo)
            res = self._run("cao-touchpad", ["gerar-xorg"], env)
            self.assertIn('Driver "libinput"', res.stdout)
            self.assertIn('Option "NaturalScrolling" "on"',
                          res.stdout)
            self.assertIn('Option "AccelSpeed" "0.50"',
                          res.stdout)
            res = self._run("cao-touchpad", ["gestos"], env)
            self.assertIn("Nao sao do libinput", res.stdout)
            # Sem DISPLAY: honesto, nao inventa touchpad.
            env2 = dict(env, DISPLAY="")
            res = self._run("cao-touchpad", ["estado"], env2)
            self.assertIn("sem sessao grafica", res.stdout)
            res = self._run("cao-touchpad", ["aplicar"], env2)
            self.assertEqual(res.returncode, 1)


class Phase23TempoMonitorLojaTests(unittest.TestCase):
    """Fase 23: tempo Open-Meteo opcional, monitor, loja updates.

    Inclui auditoria da fase 22 (calendario/notas/terminal/
    touchpad continuam presentes apos o bump 2.1 build 23).
    """

    BIN = OS_IMAGE / "config/rootfs-overlay/usr/local/bin"

    def _run(self, cli, args, env=None):
        import os
        import subprocess
        import sys
        full = dict(os.environ)
        full.update(env or {})
        return subprocess.run(
            [sys.executable, str(self.BIN / cli)] + args,
            capture_output=True, text=True, env=full, timeout=60)

    def test_phase23_markers_version_icons_audit22(self):
        shell = SHELL.read_text()
        for marker in ("app_tempo", "app_monitor", "cao-tempo",
                       "cao-monitor", "Open-Meteo",
                       "Verificar atualizações",
                       "atualizacoes", "Monitor do sistema",
                       '"tempo"', '"monitor"',
                       # auditoria fase 22
                       "app_calendario", "cao-calendario",
                       "cao-notas", "cao-terminal",
                       "cao-touchpad"):
            self.assertIn(marker, shell, marker)
        for cli, markers in (
                ("cao-tempo",
                 ("Open-Meteo", "sem GPS", "nao invento",
                  "CAO_TEMPO_API", "definir-local",
                  "geocoding-api.open-meteo.com")),
                ("cao-monitor",
                 ("/proc", "SIGTERM", "CAO_PROC_DIR",
                  "processos", "nunca o PID 1")),
                ("cao-loja",
                 ("atualizacoes", "--upgradable",
                  "remote-ls --updates", "So verificacao"))):
            text = (self.BIN / cli).read_text()
            for marker in markers:
                self.assertIn(marker, text, f"{cli}: {marker}")
        setup = (OS_IMAGE / "config/chroot-setup.sh").read_text()
        for marker in ("cao-tempo", "cao-monitor",
                       "cao-calendario", "cao-touchpad"):
            self.assertIn(marker, setup)
        packages = (OS_IMAGE / "config/packages.txt").read_text()
        self.assertIn("Fase 23", packages)
        # Auditoria: a versao avancou (fase 24); os marcadores
        # das fases 22/23 acima continuam obrigatorios.
        manifest = json.loads((OS_IMAGE / "VERSION.json").read_text())
        self.assertEqual((manifest["version"], manifest["build"]),
                         ("27.12.5", 74))
        self.assertIn("Fase 30", manifest["description"])
        release = (OS_IMAGE / "config/rootfs-overlay/etc/"
                   "cao-os-release").read_text()
        self.assertIn("VERSION=4.0", release)
        self.assertIn("BUILD=42", release)
        readme = (OS_IMAGE / "README.md").read_text()
        self.assertIn("Fase 24 (2.2 build 24)", readme)
        self.assertIn("Fase 23 (2.1 build 23)", readme)
        self.assertIn("Fase 22 (2.0 build 22)", readme)
        from importlib.machinery import SourceFileLoader
        import importlib.util
        spec = importlib.util.spec_from_loader(
            "make_icons23", SourceFileLoader(
                "make_icons23",
                str(OS_IMAGE / "config/make-icons.py")))
        gen = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(gen)
        self.assertEqual(len(gen.ICONS), 96)
        for icon in ("tempo", "monitor", "calendario",
                     "def-terminal"):
            self.assertIn(icon, gen.ICONS)

    def test_tempo_openmeteo_local_offline_cache(self):
        import tempfile
        import threading
        from http.server import BaseHTTPRequestHandler, HTTPServer
        pedidos = []

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):
                pedidos.append(self.path)
                if self.path.startswith("/search"):
                    dados = {"results": [{
                        "name": "Benavente", "admin1": "Santarem",
                        "country": "Portugal",
                        "latitude": 38.98, "longitude": -8.81}]}
                else:
                    dados = {
                        "current": {
                            "time": "2026-12-17T17:00",
                            "temperature_2m": 14.6,
                            "apparent_temperature": 13.2,
                            "relative_humidity_2m": 71,
                            "weather_code": 2,
                            "wind_speed_10m": 12.4,
                            "precipitation": 0.0},
                        "daily": {
                            "time": ["2026-12-17", "2026-12-18"],
                            "weather_code": [2, 61],
                            "temperature_2m_max": [17.0, 15.0],
                            "temperature_2m_min": [8.0, 9.0],
                            "precipitation_probability_max":
                                [10, 80]}}
                corpo = json.dumps(dados).encode()
                self.send_response(200)
                self.send_header("Content-Type",
                                 "application/json")
                self.send_header("Content-Length",
                                 str(len(corpo)))
                self.end_headers()
                self.wfile.write(corpo)

            def log_message(self, *args):
                pass

        servidor = HTTPServer(("127.0.0.1", 0), Handler)
        porta = servidor.server_address[1]
        threading.Thread(target=servidor.serve_forever,
                         daemon=True).start()
        try:
            with tempfile.TemporaryDirectory() as tmp:
                env = {
                    "CAO_TEMPO_DIR": str(Path(tmp) / "tempo"),
                    "CAO_TEMPO_API":
                        f"http://127.0.0.1:{porta}/forecast",
                    "CAO_TEMPO_GEOCODE":
                        f"http://127.0.0.1:{porta}/search"}
                # Sem local: nao adivinha, nao vai a rede.
                res = self._run("cao-tempo", ["estado"], env)
                self.assertIn("sem localizacao", res.stdout)
                res = self._run("cao-tempo", ["agora"], env)
                self.assertEqual(res.returncode, 1)
                self.assertIn("nao adivinho", res.stdout)
                self.assertEqual(pedidos, [])
                # Procurar + guardar (geocoding falso).
                res = self._run(
                    "cao-tempo",
                    ["procurar", "Benavente", "--guardar", "1"],
                    env)
                self.assertEqual(res.returncode, 0, res.stdout)
                self.assertIn("Benavente, Portugal", res.stdout)
                self.assertIn("Local guardado", res.stdout)
                # Previsao real do servidor local.
                res = self._run("cao-tempo", ["agora"], env)
                self.assertEqual(res.returncode, 0, res.stdout)
                self.assertIn("Agora: 15 C", res.stdout)
                self.assertIn("Parcialmente nublado", res.stdout)
                self.assertIn("2026-12-18", res.stdout)
                self.assertIn("Chuva leve", res.stdout)
                self.assertIn("chuva 80%", res.stdout)
                self.assertTrue(any("latitude=38.98" in p
                                    for p in pedidos))
                # Cache sem rede.
                res = self._run("cao-tempo",
                                ["agora", "--sem-rede"], env)
                self.assertEqual(res.returncode, 0, res.stdout)
                self.assertIn("Cache local de", res.stdout)
                # Offline com cache: mostra idade, rc 1.
                env_off = dict(env, CAO_TEMPO_API=(
                    "http://127.0.0.1:9/forecast"))
                res = self._run("cao-tempo", ["agora"], env_off)
                self.assertEqual(res.returncode, 1)
                self.assertIn("Sem ligacao", res.stdout)
                self.assertIn("pode estar desatualizada",
                              res.stdout)
                self.assertIn("Agora: 15 C", res.stdout)
                # Offline sem cache: nao inventa.
                env_sem = dict(env_off, CAO_TEMPO_DIR=str(
                    Path(tmp) / "outro"))
                self._run("cao-tempo",
                          ["definir-local", "Casa", "38.9",
                           "-8.8"], env_sem)
                res = self._run("cao-tempo", ["agora"], env_sem)
                self.assertEqual(res.returncode, 1)
                self.assertIn("nao invento", res.stdout)
                # Validacao de coordenadas.
                for bad in (["definir-local", "X", "99", "0"],
                            ["definir-local", "X", "abc", "0"],
                            ["procurar", "B"]):
                    self.assertEqual(
                        self._run("cao-tempo", bad, env)
                        .returncode, 2, bad)
                res = self._run("cao-tempo", ["nota"], env)
                self.assertIn("sem GPS", res.stdout)
        finally:
            servidor.shutdown()
            servidor.server_close()

    def test_monitor_proc_falso_e_terminar(self):
        import os
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            proc = Path(tmp) / "proc"
            proc.mkdir()
            (proc / "stat").write_text(
                "cpu  100 0 100 800 0 0 0 0 0 0\n"
                "cpu0 50 0 50 400 0 0 0 0 0 0\n"
                "cpu1 50 0 50 400 0 0 0 0 0 0\n")
            (proc / "meminfo").write_text(
                "MemTotal:       8000000 kB\n"
                "MemAvailable:   2000000 kB\n"
                "SwapTotal:      1000000 kB\n"
                "SwapFree:        500000 kB\n")
            (proc / "loadavg").write_text("1.50 1.00 0.50 2/100 9\n")
            (proc / "uptime").write_text("90061.0 80000.0\n")

            def fake_pid(pid, nome, rss_kb, comando):
                pasta = proc / str(pid)
                pasta.mkdir()
                # campos: estado ppid ... utime stime ... rss
                resto = ["S", "1"] + ["0"] * 9 + ["100", "50"] \
                    + ["0"] * 6 + ["20", "0", "1", "0", "0",
                                    str(rss_kb // 4)]
                (pasta / "stat").write_text(
                    f"{pid} ({nome}) " + " ".join(resto) + "\n")
                (pasta / "status").write_text(
                    f"Name:\t{nome}\nUid:\t{os.getuid()}\t"
                    f"{os.getuid()}\t{os.getuid()}\t"
                    f"{os.getuid()}\nVmRSS:\t{rss_kb} kB\n")
                (pasta / "cmdline").write_bytes(
                    comando.replace(" ", "\0").encode() + b"\0")

            fake_pid(123, "jogo fixe", 800000, "jogo --ecra-cheio")
            fake_pid(456, "shell", 100000, "cao-shell")
            env = {"CAO_PROC_DIR": str(proc),
                   "CAO_MONITOR_INTERVALO": "0"}
            res = self._run("cao-monitor", ["estado"], env)
            self.assertEqual(res.returncode, 0, res.stdout)
            self.assertIn("CPU: 0% (2 nucleo(s))", res.stdout)
            self.assertIn("RAM:", res.stdout)
            self.assertIn("(75%)", res.stdout)
            self.assertIn("Processos: 2", res.stdout)
            self.assertIn("1 dia(s) 1 h 1 min", res.stdout)
            res = self._run("cao-monitor",
                            ["estado", "--json"], env)
            dados = json.loads(res.stdout)
            self.assertEqual(dados["processos"], 2)
            self.assertEqual(len(dados["nucleos"]), 2)
            res = self._run(
                "cao-monitor",
                ["processos", "--ordenar", "memoria"], env)
            linhas = [l.split("\t") for l in res.stdout.splitlines()
                      if not l.startswith("#")]
            self.assertEqual(linhas[0][0], "123")
            self.assertEqual(linhas[0][5], "jogo fixe")
            self.assertIn("jogo --ecra-cheio", linhas[0][6])
            self.assertEqual(linhas[1][0], "456")
            # Terminar: confirmacao, dry-run, recusas.
            res = self._run("cao-monitor",
                            ["terminar", "123"], env)
            self.assertEqual(res.returncode, 1)
            self.assertIn("--confirmar", res.stdout)
            res = self._run(
                "cao-monitor",
                ["terminar", "123", "--dry-run"], env)
            self.assertEqual(res.returncode, 0, res.stdout)
            self.assertIn("SIGTERM -> jogo fixe", res.stdout)
            for bad, code in ((["terminar", "1", "--confirmar"], 1),
                              (["terminar", "999", "--confirmar"], 1),
                              (["processos", "--limite", "0"], 2),
                              (["processos", "--ordenar", "x"], 2)):
                self.assertEqual(
                    self._run("cao-monitor", bad, env)
                    .returncode, code, bad)
            res = self._run("cao-monitor", ["nota"], env)
            self.assertIn("SIGTERM", res.stdout)
            # Monitor real da VM (smoke, sem /proc falso).
            res = self._run("cao-monitor", ["estado"],
                            {"CAO_MONITOR_INTERVALO": "0.05"})
            self.assertEqual(res.returncode, 0, res.stdout)
            self.assertIn("RAM:", res.stdout)

    def test_loja_atualizacoes_falso_sem_instalar(self):
        import stat
        import subprocess
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            bindir = Path(tmp) / "bin"
            bindir.mkdir()
            scripts = {
                "apt": ("#!/bin/sh\n"
                        "echo 'Listing... Done'\n"
                        "echo 'vlc/stable 3.0 amd64 "
                        "[upgradable from: 2.0]'\n"
                        "echo 'gimp/stable 2.10 amd64 "
                        "[upgradable from: 2.8]'\n"),
                "flatpak": ("#!/bin/sh\n"
                            "echo 'org.mozilla.firefox'\n"),
                "cao-update": ("#!/bin/sh\n"
                               "echo 'Atual: C_A OS 2.1 "
                               "(build 23)'\n"
                               "echo 'Ja tens a versao mais "
                               "recente.'\n"),
            }
            for nome, texto in scripts.items():
                fake = bindir / nome
                fake.write_text(texto)
                fake.chmod(fake.stat().st_mode | stat.S_IEXEC)
            import os
            env = dict(os.environ)
            env["PATH"] = str(bindir) + ":/usr/bin:/bin"
            res = subprocess.run(
                ["sh", str(self.BIN / "cao-loja"),
                 "atualizacoes"],
                capture_output=True, text=True, env=env,
                timeout=60)
            self.assertEqual(res.returncode, 0, res.stdout)
            self.assertIn("2 pacote(s)", res.stdout)
            self.assertIn("vlc/stable", res.stdout)
            self.assertIn("1 app(s) Flatpak", res.stdout)
            self.assertIn("C_A OS 2.1", res.stdout)
            self.assertIn("So verificacao: nada foi instalado",
                          res.stdout)
            res = subprocess.run(
                ["sh", str(self.BIN / "cao-loja"),
                 "atualizacoes", "--mau"],
                capture_output=True, text=True, env=env,
                timeout=60)
            self.assertEqual(res.returncode, 2)
            res = subprocess.run(
                ["sh", str(self.BIN / "cao-loja"), "lista"],
                capture_output=True, text=True, env=env,
                timeout=60)
            self.assertIn("cao-loja atualizacoes", res.stdout)


class Phase24PdfArquivosFontesArranqueTests(unittest.TestCase):
    """Fase 24: PDF, arquivos zip/tar, fontes, arranque XDG.

    Inclui auditoria das fases 23 (tempo/monitor/loja) e 22
    (calendario/notas/terminal/touchpad) apos o bump 2.2/24.
    """

    BIN = OS_IMAGE / "config/rootfs-overlay/usr/local/bin"

    def _run(self, cli, args, env=None):
        import os
        import subprocess
        import sys
        full = dict(os.environ)
        full.update(env or {})
        return subprocess.run(
            [sys.executable, str(self.BIN / cli)] + args,
            capture_output=True, text=True, env=full, timeout=60)

    def test_phase24_markers_version_icons_audit23_22(self):
        shell = SHELL.read_text()
        for marker in ("app_pdf", "app_arquivos", "app_fontes",
                       "app_arranque", "cao-pdf", "cao-arquivos",
                       "cao-fontes", "cao-arranque",
                       "Apps de arranque", '"pdf"', '"arquivos"',
                       '"fontes"', '"arranque"',
                       "_pdf_pendente", "_arquivos_pendente",
                       # auditoria fase 23
                       "app_tempo", "app_monitor", "cao-tempo",
                       "cao-monitor", "Open-Meteo",
                       "Verificar atualizações",
                       # auditoria fase 22
                       "app_calendario", "cao-calendario",
                       "cao-notas", "cao-terminal",
                       "cao-touchpad"):
            self.assertIn(marker, shell, marker)
        for cli, markers in (
                ("cao-pdf",
                 ("pdftoppm", "pdftotext", "qpdf",
                  "extrair-paginas", "criar-texto",
                  "Nunca sobrescreve")),
                ("cao-arquivos",
                 ("zipfile", "tarfile", "zip-slip",
                  "--max-mb", "encriptado")),
                ("cao-fontes",
                 ("fc-list", "fc-cache", "CAO_FONTES_DIR",
                  ".local/share/fonts/cao")),
                ("cao-arranque",
                 ("autostart", "Hidden=true", "TryExec",
                  "OnlyShowIn", "CAO_ARRANQUE_DIR",
                  "nao passa por shell"))):
            text = (self.BIN / cli).read_text()
            for marker in markers:
                self.assertIn(marker, text, f"{cli}: {marker}")
        setup = (OS_IMAGE / "config/chroot-setup.sh").read_text()
        for marker in ("cao-pdf", "cao-arquivos", "cao-fontes",
                       "cao-arranque", "cao-tempo",
                       "cao-monitor", "cao-calendario"):
            self.assertIn(marker, setup)
        xinitrc = (OS_IMAGE / "config/rootfs-overlay/home/cao"
                   / ".xinitrc").read_text()
        self.assertIn("cao-arranque executar", xinitrc)
        packages = (OS_IMAGE / "config/packages.txt").read_text()
        self.assertIn("Fase 24", packages)
        for pkg in ("poppler-utils", "qpdf", "fontconfig"):
            self.assertIn(pkg, packages)
        manifest = json.loads((OS_IMAGE / "VERSION.json")
                              .read_text())
        self.assertEqual((manifest["version"], manifest["build"]),
                         ("27.12.5", 74))
        self.assertIn("Fase 30", manifest["description"])
        for palavra in ("desenho", "mapamental",
                        "cartoes", "tradutor", "offline"):
            self.assertIn(palavra, manifest["description"])
        release = (OS_IMAGE / "config/rootfs-overlay/etc/"
                   "cao-os-release").read_text()
        self.assertIn("VERSION=4.0", release)
        self.assertIn("BUILD=42", release)
        readme = (OS_IMAGE / "README.md").read_text()
        self.assertIn("Fase 24 (2.2 build 24)", readme)
        self.assertIn("Fase 23 (2.1 build 23)", readme)
        self.assertIn("Fase 22 (2.0 build 22)", readme)
        from importlib.machinery import SourceFileLoader
        import importlib.util
        spec = importlib.util.spec_from_loader(
            "make_icons24", SourceFileLoader(
                "make_icons24",
                str(OS_IMAGE / "config/make-icons.py")))
        gen = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(gen)
        self.assertEqual(len(gen.ICONS), 96)
        for icon in ("pdf", "arquivos", "fontes", "arranque",
                     "tempo", "monitor", "calendario"):
            self.assertIn(icon, gen.ICONS)

    def test_pdf_criar_info_texto_render_e_qpdf_falso(self):
        import stat
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            doc = tmp / "doc.pdf"
            res = self._run("cao-pdf", [
                "criar-texto", str(doc), "--texto",
                "Ola C_A OS\nSegunda linha", "--titulo",
                "Teste24"])
            self.assertEqual(res.returncode, 0, res.stdout)
            self.assertTrue(doc.read_bytes()
                            .startswith(b"%PDF-"))
            # Nao sobrescreve sem --sobrescrever.
            res = self._run("cao-pdf", [
                "criar-texto", str(doc), "--texto", "x"])
            self.assertEqual(res.returncode, 2)
            res = self._run("cao-pdf", ["info", str(doc)])
            self.assertEqual(res.returncode, 0, res.stdout)
            self.assertIn("Pages:", res.stdout)
            self.assertIn("Teste24", res.stdout)
            res = self._run("cao-pdf", ["texto", str(doc)])
            if "pdftotext nao instalado" not in res.stdout:
                self.assertIn("Ola C_A OS", res.stdout)
            png = tmp / "p1.png"
            res = self._run("cao-pdf", ["render", str(doc),
                                        "1", str(png)])
            if "pdftoppm nao instalado" not in res.stdout:
                self.assertEqual(res.returncode, 0, res.stdout)
                self.assertTrue(png.read_bytes()
                                .startswith(b"\x89PNG"))
            for bad in (["render", str(doc), "9", str(png)],
                        ["extrair-paginas", str(doc),
                         str(tmp / "o.pdf"), "5-2"],
                        ["rodar", str(doc), str(tmp / "o.pdf"),
                         "45"],
                        ["info", str(tmp / "nada.pdf")]):
                self.assertNotEqual(
                    self._run("cao-pdf", bad).returncode, 0, bad)
            # qpdf falso com registo: juntar/rodar/anotar/
            # extrair constroem os argumentos certos e a saida
            # aparece (o falso copia a 1a entrada p/ a saida).
            bindir = tmp / "bin"
            bindir.mkdir()
            log = tmp / "qpdf.log"
            fake = bindir / "qpdf"
            fake.write_text(
                "#!/bin/sh\n"
                f'echo "$@" >> "{log}"\n'
                'for last; do :; done\n'
                'for a in "$@"; do case "$a" in *.pdf) '
                'cp "$a" "$last" 2>/dev/null; break;; esac; '
                'done\n')
            fake.chmod(fake.stat().st_mode | stat.S_IEXEC)
            import os
            env = {"PATH": str(bindir) + ":" + os.environ["PATH"]}
            doc2 = tmp / "doc2.pdf"
            self._run("cao-pdf", ["criar-texto", str(doc2),
                                  "--texto", "outro"])
            junto = tmp / "junto.pdf"
            res = self._run("cao-pdf",
                            ["juntar", str(junto), str(doc),
                             str(doc2)], env)
            self.assertEqual(res.returncode, 0, res.stdout)
            self.assertTrue(junto.exists())
            res = self._run("cao-pdf",
                            ["rodar", str(doc),
                             str(tmp / "rodado.pdf"), "90",
                             "--paginas", "1"], env)
            self.assertEqual(res.returncode, 0, res.stdout)
            res = self._run("cao-pdf",
                            ["anotar", str(doc),
                             str(tmp / "anotado.pdf"),
                             "--texto", "Visto!"], env)
            self.assertEqual(res.returncode, 0, res.stdout)
            res = self._run("cao-pdf",
                            ["extrair-paginas", str(doc),
                             str(tmp / "pag1.pdf"), "1"], env)
            self.assertEqual(res.returncode, 0, res.stdout)
            registo = log.read_text()
            self.assertIn("--empty --pages", registo)
            self.assertIn("--rotate=+90:1", registo)
            self.assertIn("--overlay", registo)
            self.assertIn("--to=1", registo)
            self.assertIn("--pages . 1 --", registo)
            res = self._run("cao-pdf", ["nota"])
            self.assertIn("Nao edita", res.stdout)

    def test_arquivos_zip_tar_e_recusas(self):
        import tarfile
        import tempfile
        import zipfile
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            pasta = tmp / "pasta"
            (pasta / "sub").mkdir(parents=True)
            (pasta / "a.txt").write_text("ola")
            (pasta / "sub" / "b.txt").write_text("mundo")
            try:
                (pasta / "link.txt").symlink_to(pasta / "a.txt")
            except OSError:
                pass
            for nome in ("x.zip", "x.tar.gz", "x.tar.xz"):
                arq = tmp / nome
                res = self._run("cao-arquivos",
                                ["criar", str(arq), str(pasta)])
                self.assertEqual(res.returncode, 0, res.stdout)
                res = self._run("cao-arquivos",
                                ["listar", str(arq)])
                self.assertIn("pasta/a.txt", res.stdout)
                self.assertIn("pasta/sub/b.txt", res.stdout)
                self.assertNotIn("link.txt", res.stdout)
                res = self._run("cao-arquivos",
                                ["verificar", str(arq)])
                self.assertEqual(res.returncode, 0, res.stdout)
                destino = tmp / ("out-" + nome)
                res = self._run("cao-arquivos",
                                ["extrair", str(arq),
                                 "--destino", str(destino)])
                self.assertEqual(res.returncode, 0, res.stdout)
                self.assertEqual(
                    (destino / "pasta/sub/b.txt").read_text(),
                    "mundo")
                # Sem --sobrescrever, segunda extracao recusa.
                res = self._run("cao-arquivos",
                                ["extrair", str(arq),
                                 "--destino", str(destino)])
                self.assertNotEqual(res.returncode, 0)
            # Zip-slip e caminho absoluto: recusados, nada fora.
            mau = tmp / "mau.zip"
            with zipfile.ZipFile(mau, "w") as zf:
                zf.writestr("../fuga.txt", "x")
                zf.writestr("bom.txt", "y")
            destino = tmp / "out-mau"
            res = self._run("cao-arquivos",
                            ["extrair", str(mau), "--destino",
                             str(destino)])
            self.assertNotEqual(res.returncode, 0)
            self.assertIn("perigoso", res.stdout)
            self.assertFalse((tmp / "fuga.txt").exists())
            self.assertFalse((destino / "bom.txt").exists())
            # Tar com symlink: recusado.
            mau_tar = tmp / "mau.tar"
            with tarfile.open(mau_tar, "w") as tf:
                info = tarfile.TarInfo("link")
                info.type = tarfile.SYMTYPE
                info.linkname = "/etc/passwd"
                tf.addfile(info)
            res = self._run("cao-arquivos",
                            ["extrair", str(mau_tar),
                             "--destino", str(tmp / "out-tar")])
            self.assertNotEqual(res.returncode, 0)
            self.assertIn("ligacao", res.stdout)
            # Bomba acima do limite.
            grande = tmp / "grande.zip"
            with zipfile.ZipFile(grande, "w",
                                 zipfile.ZIP_DEFLATED) as zf:
                zf.writestr("zero.bin", b"\0" * (2 * 1024 * 1024))
            res = self._run("cao-arquivos",
                            ["extrair", str(grande), "--destino",
                             str(tmp / "out-grande"),
                             "--max-mb", "1"])
            self.assertNotEqual(res.returncode, 0)
            self.assertIn("Recuso", res.stdout)
            res = self._run("cao-arquivos", ["nota"])
            self.assertIn("zip-slip", res.stdout)

    def test_fontes_fc_falso_instalar_remover(self):
        import stat
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            bindir = tmp / "bin"
            bindir.mkdir()
            fonte_user = tmp / "fontes-user"
            log = tmp / "fc.log"
            fake_list = bindir / "fc-list"
            fake_list.write_text(
                "#!/bin/sh\n"
                f'echo "fc-list $@" >> "{log}"\n'
                "printf '/usr/share/fonts/DejaVuSans.ttf\\t"
                "DejaVu Sans\\tBook\\n'\n"
                f"printf '{fonte_user}/Minha.ttf\\t"
                "Minha Fonte\\tRegular\\n'\n")
            fake_cache = bindir / "fc-cache"
            fake_cache.write_text(
                "#!/bin/sh\n"
                f'echo "fc-cache $@" >> "{log}"\n')
            for fake in (fake_list, fake_cache):
                fake.chmod(fake.stat().st_mode | stat.S_IEXEC)
            import os
            env = {"CAO_FONTES_DIR": str(fonte_user),
                   "PATH": str(bindir) + ":/usr/bin:/bin",
                   "HOME": str(tmp)}
            res = self._run("cao-fontes", ["listar"], env)
            self.assertEqual(res.returncode, 0, res.stdout)
            self.assertIn("DejaVu Sans\tBook\tsistema",
                          res.stdout)
            self.assertIn("Minha Fonte\tRegular\tutilizador",
                          res.stdout)
            res = self._run("cao-fontes",
                            ["listar", "--procurar", "minha"],
                            env)
            self.assertIn("Minha Fonte", res.stdout)
            self.assertNotIn("DejaVu", res.stdout)
            # Instalar fonte verdadeira (magic TTF) e falsa.
            boa = tmp / "Nova.ttf"
            boa.write_bytes(b"\x00\x01\x00\x00" + b"\0" * 64)
            res = self._run("cao-fontes",
                            ["instalar", str(boa)], env)
            self.assertEqual(res.returncode, 0, res.stdout)
            self.assertTrue((fonte_user / "Nova.ttf").exists())
            self.assertIn("fc-cache", log.read_text())
            falsa = tmp / "Falsa.ttf"
            falsa.write_text("isto nao e uma fonte")
            res = self._run("cao-fontes",
                            ["instalar", str(falsa)], env)
            self.assertNotEqual(res.returncode, 0)
            self.assertFalse((fonte_user / "Falsa.ttf").exists())
            # Remover: confirmacao e so da pasta do utilizador.
            res = self._run("cao-fontes",
                            ["remover", "Nova.ttf"], env)
            self.assertNotEqual(res.returncode, 0)
            res = self._run("cao-fontes",
                            ["remover", "../Nova.ttf",
                             "--confirmar"], env)
            self.assertEqual(res.returncode, 2)
            res = self._run("cao-fontes",
                            ["remover", "Nova.ttf",
                             "--confirmar"], env)
            self.assertEqual(res.returncode, 0, res.stdout)
            self.assertFalse((fonte_user / "Nova.ttf").exists())
            res = self._run("cao-fontes", ["nota"], env)
            self.assertIn("sem", res.stdout)

    def test_arranque_xdg_completo(self):
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            user = tmp / "autostart"
            sistema = tmp / "sistema"
            sistema.mkdir()
            (sistema / "sistema-app.desktop").write_text(
                "[Desktop Entry]\nType=Application\n"
                "Name=App do Sistema\nExec=echo sistema\n")
            (sistema / "gnome-only.desktop").write_text(
                "[Desktop Entry]\nType=Application\n"
                "Name=So GNOME\nExec=echo gnome\n"
                "OnlyShowIn=GNOME;\n")
            env = {"CAO_ARRANQUE_DIR": str(user),
                   "CAO_ARRANQUE_SISTEMA": str(sistema),
                   "CAO_ARRANQUE_RUNTIME": str(tmp / "runtime"),
                   "CAO_ARRANQUE_LOG": str(tmp / "arranque.log"),
                   "XDG_CURRENT_DESKTOP": "C_A"}
            res = self._run("cao-arranque", ["listar"], env)
            self.assertIn("sistema-app\tativo\tsistema",
                          res.stdout)
            # Adicionar (comando com espacos) + listar/mostrar.
            marcador = tmp / "correu.txt"
            res = self._run("cao-arranque", [
                "adicionar", "O Meu Toque",
                f"python3 -c \"open('{marcador}','w')"
                ".write('ok')\""], env)
            self.assertEqual(res.returncode, 0, res.stdout)
            self.assertTrue((user / "o-meu-toque.desktop")
                            .exists())
            res = self._run("cao-arranque",
                            ["mostrar", "o-meu-toque"], env)
            self.assertIn("O Meu Toque", res.stdout)
            # Desativar sistema = copia Hidden; ativar remove-a.
            res = self._run("cao-arranque",
                            ["desativar", "sistema-app"], env)
            self.assertEqual(res.returncode, 0, res.stdout)
            copia = (user / "sistema-app.desktop").read_text()
            self.assertIn("Hidden=true", copia)
            res = self._run("cao-arranque", ["listar"], env)
            self.assertIn("sistema-app\tdesativado\tutilizador",
                          res.stdout)
            res = self._run("cao-arranque",
                            ["ativar", "sistema-app"], env)
            self.assertEqual(res.returncode, 0, res.stdout)
            self.assertFalse((user / "sistema-app.desktop")
                             .exists())
            # Remover sistema recusa; remover o meu confirma.
            res = self._run("cao-arranque",
                            ["remover", "sistema-app",
                             "--confirmar"], env)
            self.assertNotEqual(res.returncode, 0)
            # Executar a serio: corre o meu, salta OnlyShowIn.
            res = self._run("cao-arranque", ["executar"], env)
            self.assertEqual(res.returncode, 0, res.stdout)
            self.assertIn("arranquei o-meu-toque", res.stdout)
            self.assertIn("salto gnome-only", res.stdout)
            import time
            for _ in range(50):
                if marcador.exists():
                    break
                time.sleep(0.1)
            self.assertEqual(marcador.read_text(), "ok")
            # Segunda vez na sessao: marcador bloqueia.
            res = self._run("cao-arranque", ["executar"], env)
            self.assertIn("Ja correu nesta sessao", res.stdout)
            res = self._run("cao-arranque",
                            ["executar", "--seco"], env)
            self.assertIn("[seco]", res.stdout)
            res = self._run("cao-arranque",
                            ["remover", "o-meu-toque",
                             "--confirmar"], env)
            self.assertEqual(res.returncode, 0, res.stdout)
            self.assertFalse((user / "o-meu-toque.desktop")
                             .exists())
            res = self._run("cao-arranque", ["nota"], env)
            self.assertIn("Hidden=true", res.stdout)


class Phase25MusicaImagemCofrePomodoroTests(unittest.TestCase):
    """Fase 25: musica local, imagens, cofre, pomodoro.

    Inclui auditoria das fases 24 (pdf/arquivos/fontes/
    arranque) e 22 (calendario/notas/terminal/touchpad)
    apos o bump 2.3/25.
    """

    BIN = OS_IMAGE / "config/rootfs-overlay/usr/local/bin"

    def _run(self, cli, args, env=None):
        import os
        import subprocess
        import sys
        full = dict(os.environ)
        full.update(env or {})
        return subprocess.run(
            [sys.executable, str(self.BIN / cli)] + args,
            capture_output=True, text=True, env=full, timeout=60)

    def test_phase25_markers_version_icons_audit24_22(self):
        shell = SHELL.read_text()
        for marker in ("app_musica", "app_imagem", "app_cofre",
                       "app_pomodoro", "cao-musica",
                       "cao-imagem", "cao-cofre",
                       "cao-pomodoro", "Pomodoro e hábitos",
                       '"musica"', '"imagem"', '"cofre"',
                       '"pomodoro"', "_musica_pendente",
                       "_imagem_pendente", "musica-app",
                       "imagem-app",
                       # auditoria fase 24
                       "app_pdf", "app_arquivos", "app_fontes",
                       "app_arranque", "cao-pdf",
                       "cao-arquivos", "cao-fontes",
                       "cao-arranque",
                       # auditoria fase 22
                       "app_calendario", "cao-calendario",
                       "cao-notas", "cao-terminal",
                       "cao-touchpad"):
            self.assertIn(marker, shell, marker)
        for cli, markers in (
                ("cao-musica",
                 ("ffplay", "ffprobe", "playlist-criar",
                  "SIGSTOP", "CAO_MUSICA_PASTA",
                  "Sem streaming")),
                ("cao-imagem",
                 ("Pillow", "redimensionar", "espelhar",
                  "cinzento", "nunca e mexido",
                  "EXIF")),
                ("cao-cofre",
                 ("AESGCM", "PBKDF2HMAC", "600_000",
                  "CAO_COFRE_SENHA", "NUNCA vai em argv",
                  "nao ha recuperacao")),
                ("cao-pomodoro",
                 ("habito-marcar", "estatisticas",
                  "CAO_POMODORO_AGORA", "pausa longa",
                  "sequencia"))):
            text = (self.BIN / cli).read_text()
            for marker in markers:
                self.assertIn(marker, text, f"{cli}: {marker}")
        setup = (OS_IMAGE / "config/chroot-setup.sh").read_text()
        for marker in ("cao-musica", "cao-imagem", "cao-cofre",
                       "cao-pomodoro", "cao-pdf", "cao-arranque",
                       "cao-calendario"):
            self.assertIn(marker, setup)
        packages = (OS_IMAGE / "config/packages.txt").read_text()
        self.assertIn("Fase 25", packages)
        for pkg in ("ffmpeg", "python3-pil",
                    "python3-cryptography"):
            self.assertIn(pkg, packages)
        manifest = json.loads((OS_IMAGE / "VERSION.json")
                              .read_text())
        self.assertEqual((manifest["version"], manifest["build"]),
                         ("27.12.5", 74))
        self.assertIn("Fase 30", manifest["description"])
        for palavra in ("desenho", "mapamental",
                        "cartoes", "tradutor", "offline"):
            self.assertIn(palavra, manifest["description"])
        release = (OS_IMAGE / "config/rootfs-overlay/etc/"
                   "cao-os-release").read_text()
        self.assertIn("VERSION=4.0", release)
        self.assertIn("BUILD=42", release)
        readme = (OS_IMAGE / "README.md").read_text()
        self.assertIn("Fase 25 (2.3 build 25)", readme)
        self.assertIn("Fase 24 (2.2 build 24)", readme)
        self.assertIn("Fase 22", readme)
        from importlib.machinery import SourceFileLoader
        import importlib.util
        spec = importlib.util.spec_from_loader(
            "make_icons25", SourceFileLoader(
                "make_icons25",
                str(OS_IMAGE / "config/make-icons.py")))
        gen = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(gen)
        self.assertEqual(len(gen.ICONS), 96)
        for icon in ("musica-app", "imagem-app", "cofre",
                     "pomodoro", "pdf", "arranque",
                     "calendario"):
            self.assertIn(icon, gen.ICONS)

    def test_musica_biblioteca_playlist_ffplay_falso(self):
        import stat
        import tempfile
        import time
        import wave
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            pasta = tmp / "Musica"
            pasta.mkdir()
            for nome in ("alfa.wav", "beta.wav"):
                with wave.open(str(pasta / nome), "wb") as wav:
                    wav.setnchannels(1)
                    wav.setsampwidth(2)
                    wav.setframerate(8000)
                    wav.writeframes(b"\x00\x00" * 8000)
            registo = tmp / "ffplay.log"
            falso = tmp / "ffplay"
            falso.write_text(
                "#!/bin/sh\n"
                f"echo \"$@\" >> {registo}\n"
                "sleep 30\n")
            falso.chmod(falso.stat().st_mode | stat.S_IEXEC)
            env = {"CAO_MUSICA_PASTA": str(pasta),
                   "CAO_MUSICA_DIR": str(tmp / "dados"),
                   "CAO_MUSICA_FFPLAY": str(falso)}
            res = self._run("cao-musica", ["listar"], env)
            self.assertEqual(res.returncode, 0, res.stdout)
            self.assertIn("alfa", res.stdout)
            self.assertIn("beta", res.stdout)
            res = self._run("cao-musica",
                            ["listar", "--procurar", "alf"], env)
            self.assertIn("alfa", res.stdout)
            self.assertNotIn("beta", res.stdout)
            res = self._run("cao-musica", ["info", "1"], env)
            self.assertIn("alfa.wav", res.stdout)
            # Playlist completa.
            self._run("cao-musica",
                      ["playlist-criar", "Favoritas"], env)
            res = self._run("cao-musica",
                            ["playlist-adicionar", "Favoritas",
                             "1"], env)
            self.assertIn("Adicionado", res.stdout)
            self._run("cao-musica",
                      ["playlist-adicionar", "Favoritas", "2"],
                      env)
            res = self._run("cao-musica",
                            ["playlist-mostrar", "Favoritas"],
                            env)
            self.assertIn("alfa", res.stdout)
            self.assertIn("beta", res.stdout)
            res = self._run("cao-musica",
                            ["tocar", "1", "--dry-run"], env)
            self.assertIn("[dry-run]", res.stdout)
            # Tocar a serio com ffplay falso: pausa/seguinte/parar.
            res = self._run("cao-musica",
                            ["tocar-lista", "Favoritas"], env)
            self.assertEqual(res.returncode, 0, res.stdout)
            self.assertIn("A tocar: alfa.wav", res.stdout)
            for _ in range(50):
                if registo.exists():
                    break
                time.sleep(0.1)
            self.assertIn("alfa.wav", registo.read_text())
            self.assertIn("-nodisp", registo.read_text())
            res = self._run("cao-musica", ["a-tocar"], env)
            self.assertIn("a tocar", res.stdout)
            res = self._run("cao-musica", ["pausa"], env)
            self.assertIn("Pausado", res.stdout)
            res = self._run("cao-musica", ["a-tocar"], env)
            self.assertIn("pausado", res.stdout)
            res = self._run("cao-musica", ["continuar"], env)
            self.assertIn("continuar", res.stdout)
            res = self._run("cao-musica", ["seguinte"], env)
            self.assertIn("beta.wav", res.stdout)
            res = self._run("cao-musica", ["seguinte"], env)
            self.assertIn("Fim da fila", res.stdout)
            res = self._run("cao-musica", ["parar"], env)
            self.assertEqual(res.returncode, 0)
            res = self._run("cao-musica",
                            ["playlist-remover", "Favoritas"],
                            env)
            self.assertEqual(res.returncode, 2)
            res = self._run("cao-musica",
                            ["playlist-remover", "Favoritas",
                             "--confirmar"], env)
            self.assertIn("removida", res.stdout)
            res = self._run("cao-musica", ["nota"], env)
            self.assertIn("local", res.stdout)

    def test_imagem_editar_real(self):
        import tempfile
        try:
            from PIL import Image
        except Exception:
            self.skipTest("Pillow nao disponivel")
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            origem = tmp / "foto.png"
            Image.new("RGBA", (120, 80),
                      (255, 122, 26, 255)).save(origem)
            res = self._run("cao-imagem", ["info", str(origem)])
            self.assertIn("120x80", res.stdout)
            res = self._run("cao-imagem",
                            ["listar", str(tmp)])
            self.assertIn("foto.png", res.stdout)
            # Converter + nao sobrescrever entrada/saida.
            jpg = tmp / "foto.jpg"
            res = self._run("cao-imagem",
                            ["converter", str(origem), str(jpg)])
            self.assertEqual(res.returncode, 0, res.stdout)
            self.assertEqual(Image.open(jpg).format, "JPEG")
            res = self._run("cao-imagem",
                            ["converter", str(origem), str(jpg)])
            self.assertEqual(res.returncode, 2)
            res = self._run("cao-imagem",
                            ["converter", str(origem),
                             str(origem), "--sobrescrever"])
            self.assertEqual(res.returncode, 2)
            # Redimensionar/rodar/espelhar/cortar/ajustar/cinzento.
            metade = tmp / "metade.png"
            self._run("cao-imagem",
                      ["redimensionar", str(origem), str(metade),
                       "--percentagem", "50"])
            self.assertEqual(Image.open(metade).size, (60, 40))
            rodada = tmp / "rodada.png"
            self._run("cao-imagem",
                      ["rodar", str(origem), str(rodada), "90"])
            self.assertEqual(Image.open(rodada).size, (80, 120))
            espelho = tmp / "espelho.png"
            res = self._run("cao-imagem",
                            ["espelhar", str(origem),
                             str(espelho), "horizontal"])
            self.assertEqual(res.returncode, 0, res.stdout)
            corte = tmp / "corte.png"
            self._run("cao-imagem",
                      ["cortar", str(origem), str(corte),
                       "10", "10", "50", "30"])
            self.assertEqual(Image.open(corte).size, (50, 30))
            res = self._run("cao-imagem",
                            ["cortar", str(origem),
                             str(tmp / "x.png"),
                             "100", "0", "50", "30"])
            self.assertEqual(res.returncode, 2)
            claro = tmp / "claro.png"
            self._run("cao-imagem",
                      ["ajustar", str(origem), str(claro),
                       "--brilho", "0.5"])
            self.assertLess(
                Image.open(claro).convert("RGB")
                .getpixel((0, 0))[0], 200)
            cinzento = tmp / "cinzento.png"
            self._run("cao-imagem",
                      ["cinzento", str(origem), str(cinzento)])
            self.assertEqual(Image.open(cinzento).mode, "L")
            # Original intacto.
            self.assertEqual(Image.open(origem).size, (120, 80))
            res = self._run("cao-imagem", ["nota"])
            self.assertIn("ficheiro novo", res.stdout)

    def test_cofre_encriptado_real(self):
        import stat
        import tempfile
        try:
            import cryptography  # noqa: F401
        except Exception:
            self.skipTest("cryptography nao disponivel")
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            env = {"CAO_COFRE_DIR": str(tmp / "cofre"),
                   "CAO_COFRE_SENHA": "mestra-super-secreta"}
            res = self._run("cao-cofre", ["estado"], env)
            self.assertIn("Sem cofre", res.stdout)
            # Mestra curta recusada.
            curto = dict(env, CAO_COFRE_SENHA="curta")
            res = self._run("cao-cofre", ["criar"], curto)
            self.assertEqual(res.returncode, 2)
            res = self._run("cao-cofre", ["criar"], env)
            self.assertEqual(res.returncode, 0, res.stdout)
            ficheiro = tmp / "cofre" / "cofre.json"
            self.assertEqual(
                stat.S_IMODE(ficheiro.stat().st_mode), 0o600)
            # Adicionar: senha da entrada nunca em argv.
            entrada = dict(
                env, CAO_COFRE_ENTRADA_SENHA="senha-do-banco-123")
            res = self._run("cao-cofre",
                            ["adicionar", "Banco",
                             "--utilizador", "miguel",
                             "--url", "https://banco.pt"],
                            entrada)
            self.assertEqual(res.returncode, 0, res.stdout)
            # Nada em texto simples no ficheiro.
            bruto = ficheiro.read_text()
            self.assertNotIn("senha-do-banco-123", bruto)
            self.assertNotIn("Banco", bruto)
            self.assertNotIn("miguel", bruto)
            # Listar nao mostra senhas; mostrar mascara.
            res = self._run("cao-cofre", ["listar"], env)
            self.assertIn("Banco", res.stdout)
            self.assertNotIn("senha-do-banco", res.stdout)
            res = self._run("cao-cofre", ["mostrar", "Banco"],
                            env)
            self.assertNotIn("senha-do-banco", res.stdout)
            res = self._run("cao-cofre",
                            ["mostrar", "Banco", "--revelar"],
                            env)
            self.assertIn("senha-do-banco-123", res.stdout)
            # Mestra errada nao abre.
            errada = dict(env, CAO_COFRE_SENHA="mestra-errada-1")
            res = self._run("cao-cofre", ["listar"], errada)
            self.assertEqual(res.returncode, 1)
            self.assertIn("errada", res.stdout)
            # Gerar: comprimento e classes.
            res = self._run("cao-cofre",
                            ["gerar", "--comprimento", "24"])
            gerada = res.stdout.strip()
            self.assertEqual(len(gerada), 24)
            self.assertTrue(any(c.isdigit() for c in gerada))
            self.assertTrue(any(c.isupper() for c in gerada))
            res = self._run("cao-cofre",
                            ["gerar", "--sem-simbolos"])
            self.assertTrue(res.stdout.strip().isalnum())
            # Mudar mestra: antiga deixa de abrir, nova abre.
            nova = dict(env,
                        CAO_COFRE_NOVA_SENHA="nova-mestra-456")
            res = self._run("cao-cofre", ["mudar-mestra"], nova)
            self.assertEqual(res.returncode, 0, res.stdout)
            res = self._run("cao-cofre", ["listar"], env)
            self.assertEqual(res.returncode, 1)
            env2 = dict(env, CAO_COFRE_SENHA="nova-mestra-456")
            res = self._run("cao-cofre", ["listar"], env2)
            self.assertIn("Banco", res.stdout)
            # Apagar com confirmacao.
            res = self._run("cao-cofre", ["apagar", "Banco"],
                            env2)
            self.assertEqual(res.returncode, 2)
            res = self._run("cao-cofre",
                            ["apagar", "Banco", "--confirmar"],
                            env2)
            self.assertIn("Apagado", res.stdout)
            # Adulteracao detetada (AES-GCM).
            dados = json.loads(ficheiro.read_text())
            dados["cifrado"] = dados["cifrado"][:-4] + "AAAA"
            ficheiro.write_text(json.dumps(dados))
            res = self._run("cao-cofre", ["listar"], env2)
            self.assertEqual(res.returncode, 1)
            res = self._run("cao-cofre", ["nota"], env2)
            self.assertIn("AES-256-GCM", res.stdout)

    def test_pomodoro_relogio_injetado_e_habitos(self):
        import tempfile
        import time
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            base = time.mktime((2026, 12, 17, 10, 0, 0,
                                0, 0, -1))

            def env(quando):
                return {"CAO_POMODORO_DIR": str(tmp / "dados"),
                        "CAO_POMODORO_AGORA": str(quando)}

            res = self._run("cao-pomodoro", ["estado"],
                            env(base))
            self.assertIn("parado", res.stdout)
            res = self._run("cao-pomodoro",
                            ["iniciar", "--foco", "25",
                             "--pausa", "5", "--longa", "15",
                             "--ciclos", "2"], env(base))
            self.assertEqual(res.returncode, 0, res.stdout)
            res = self._run("cao-pomodoro", ["estado"],
                            env(base + 60))
            self.assertIn("Foco 24:00", res.stdout)
            self.assertIn("fase=foco", res.stdout)
            # Pausar congela; continuar retoma.
            self._run("cao-pomodoro", ["pausar"], env(base + 60))
            res = self._run("cao-pomodoro", ["estado"],
                            env(base + 3600))
            self.assertIn("pausado", res.stdout)
            self.assertIn("restante=1440", res.stdout)
            self._run("cao-pomodoro", ["continuar"],
                      env(base + 3600))
            # Foco 1 conclui -> pausa; pausa -> foco 2;
            # foco 2 -> pausa longa; longa -> concluido.
            t = base + 3600 + 1440
            res = self._run("cao-pomodoro", ["estado"], env(t))
            self.assertIn("fase=pausa", res.stdout)
            res = self._run("cao-pomodoro", ["estado"],
                            env(t + 300))
            self.assertIn("fase=foco", res.stdout)
            self.assertIn("ciclo=2", res.stdout)
            res = self._run("cao-pomodoro", ["estado"],
                            env(t + 300 + 1500))
            self.assertIn("fase=longa", res.stdout)
            res = self._run("cao-pomodoro", ["estado"],
                            env(t + 300 + 1500 + 900))
            self.assertIn("concluido", res.stdout)
            res = self._run("cao-pomodoro", ["historico"],
                            env(t))
            self.assertEqual(res.stdout.count("25 min"), 2)
            res = self._run("cao-pomodoro", ["estatisticas"],
                            env(t))
            self.assertIn("Sessoes concluidas: 2", res.stdout)
            # Habitos: sequencia de 3 dias.
            self._run("cao-pomodoro",
                      ["habito-adicionar", "Violino"], env(base))
            for dia in ("2026-12-15", "2026-12-16",
                        "2026-12-17"):
                res = self._run("cao-pomodoro",
                                ["habito-marcar", "Violino",
                                 "--data", dia], env(base))
                self.assertEqual(res.returncode, 0, res.stdout)
            res = self._run("cao-pomodoro", ["habitos"],
                            env(base))
            self.assertIn("Violino\tfeito\tsequencia 3",
                          res.stdout)
            self.assertIn("semana 3/7", res.stdout)
            res = self._run("cao-pomodoro",
                            ["habito-desmarcar", "Violino"],
                            env(base))
            self.assertIn("desmarcado", res.stdout)
            res = self._run("cao-pomodoro", ["habitos"],
                            env(base))
            self.assertIn("por fazer", res.stdout)
            self.assertIn("sequencia 2", res.stdout)
            res = self._run("cao-pomodoro",
                            ["habito-remover", "Violino"],
                            env(base))
            self.assertEqual(res.returncode, 2)
            res = self._run("cao-pomodoro",
                            ["habito-remover", "Violino",
                             "--confirmar"], env(base))
            self.assertIn("removido", res.stdout)
            res = self._run("cao-pomodoro", ["nota"], env(base))
            self.assertIn("locais", res.stdout)


class Phase26VideoLivrosCalcConversorTests(unittest.TestCase):
    """Fase 26: video, livros, calculadora, conversor.

    Inclui auditoria das fases 25 (musica/imagem/cofre/
    pomodoro) e 22 (calendario/notas/terminal/touchpad)
    apos o bump 2.4/26.
    """

    BIN = OS_IMAGE / "config/rootfs-overlay/usr/local/bin"

    def _run(self, cli, args, env=None):
        import os
        import subprocess
        import sys
        full = dict(os.environ)
        full.update(env or {})
        return subprocess.run(
            [sys.executable, str(self.BIN / cli)] + args,
            capture_output=True, text=True, env=full, timeout=60)

    def test_phase26_markers_version_icons_audit25_22(self):
        shell = SHELL.read_text()
        for marker in ("app_video", "app_livros",
                       "app_conversor", "app_calculadora",
                       "cao-video", "cao-livro",
                       "cao-calculadora", "cao-conversor",
                       '"video"', '"livros"', '"conversor"',
                       "_video_pendente", "_livro_pendente",
                       "video-app", "Desenhar gráfica",
                       "moeda OFFLINE",
                       # auditoria fase 25
                       "app_musica", "app_imagem", "app_cofre",
                       "app_pomodoro", "cao-musica",
                       "cao-imagem", "cao-cofre",
                       "cao-pomodoro",
                       # auditoria fase 22
                       "app_calendario", "cao-calendario",
                       "cao-notas", "cao-terminal",
                       "cao-touchpad"):
            self.assertIn(marker, shell, marker)
        for cli, markers in (
                ("cao-video",
                 ("ffplay", "ffprobe", "miniatura",
                  "SIGSTOP", "CAO_VIDEO_PASTA",
                  "Sem streaming", "DRM")),
                ("cao-livro",
                 ("container.xml", "encryption.xml",
                  "progresso", "CAO_LIVRO_PASTA",
                  "sem DRM")),
                ("cao-calculadora",
                 ("ast.parse", "grafica", "historico",
                  "--graus", "sem eval",
                  "CAO_CALCULADORA_DIR")),
                ("cao-conversor",
                 ("1609.344", "MOEDAS_REF", "taxa-definir",
                  "OFFLINE", "NAO e tempo real",
                  "CAO_CONVERSOR_DIR"))):
            text = (self.BIN / cli).read_text()
            for marker in markers:
                self.assertIn(marker, text, f"{cli}: {marker}")
        setup = (OS_IMAGE / "config/chroot-setup.sh").read_text()
        for marker in ("cao-video", "cao-livro",
                       "cao-calculadora", "cao-conversor",
                       "cao-musica", "cao-pomodoro",
                       "cao-calendario"):
            self.assertIn(marker, setup)
        packages = (OS_IMAGE / "config/packages.txt").read_text()
        self.assertIn("Fase 26", packages)
        self.assertIn("ffmpeg", packages)
        manifest = json.loads((OS_IMAGE / "VERSION.json")
                              .read_text())
        self.assertEqual((manifest["version"],
                          manifest["build"]), ("27.12.5", 74))
        self.assertIn("Fase 30", manifest["description"])
        for palavra in ("desenho", "mapamental",
                        "cartoes", "tradutor", "offline"):
            self.assertIn(palavra, manifest["description"])
        release = (OS_IMAGE / "config/rootfs-overlay/etc/"
                   "cao-os-release").read_text()
        self.assertIn("VERSION=4.0", release)
        self.assertIn("BUILD=42", release)
        readme = (OS_IMAGE / "README.md").read_text()
        self.assertIn("Fase 26 (2.4 build 26)", readme)
        self.assertIn("Fase 25 (2.3 build 25)", readme)
        self.assertIn("Fase 22", readme)
        from importlib.machinery import SourceFileLoader
        import importlib.util
        spec = importlib.util.spec_from_loader(
            "make_icons26", SourceFileLoader(
                "make_icons26",
                str(OS_IMAGE / "config/make-icons.py")))
        gen = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(gen)
        self.assertEqual(len(gen.ICONS), 96)
        for icon in ("video-app", "livros", "conversor",
                     "musica-app", "pomodoro", "calendario"):
            self.assertIn(icon, gen.ICONS)

    def test_video_biblioteca_ffplay_falso_miniatura(self):
        import stat
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            pasta = tmp / "Videos"
            pasta.mkdir()
            (pasta / "filme.mp4").write_bytes(b"\x00" * 2048)
            (pasta / "clip.webm").write_bytes(b"\x00" * 512)
            registo = tmp / "ffplay.log"
            falso = tmp / "ffplay"
            falso.write_text(
                "#!/bin/sh\n"
                f'echo "$@" >> {registo}\n'
                "sleep 30\n")
            falso.chmod(falso.stat().st_mode | stat.S_IEXEC)
            ffmpeg_falso = tmp / "ffmpeg"
            ffmpeg_falso.write_text(
                "#!/bin/sh\n"
                'for a in "$@"; do ultimo="$a"; done\n'
                'printf PNG > "$ultimo"\n')
            ffmpeg_falso.chmod(
                ffmpeg_falso.stat().st_mode | stat.S_IEXEC)
            env = {"CAO_VIDEO_PASTA": str(pasta),
                   "CAO_VIDEO_DIR": str(tmp / "dados"),
                   "CAO_VIDEO_FFPLAY": str(falso),
                   "CAO_VIDEO_FFMPEG": str(ffmpeg_falso),
                   "CAO_VIDEO_FFPROBE": "/nonexistent/ffprobe"}
            res = self._run("cao-video", ["listar"], env)
            self.assertEqual(res.returncode, 0, res.stdout)
            self.assertIn("filme", res.stdout)
            self.assertIn("clip", res.stdout)
            res = self._run("cao-video",
                            ["listar", "--procurar", "film"],
                            env)
            self.assertIn("filme", res.stdout)
            self.assertNotIn("clip", res.stdout)
            res = self._run("cao-video", ["info", "2"], env)
            self.assertIn("filme.mp4", res.stdout)
            res = self._run("cao-video",
                            ["tocar", "2", "--inicio", "30",
                             "--dry-run"], env)
            self.assertIn("[dry-run]", res.stdout)
            self.assertIn("-ss 30", res.stdout)
            res = self._run("cao-video", ["tocar", "2"], env)
            self.assertIn("A ver: filme.mp4", res.stdout)
            res = self._run("cao-video", ["a-tocar"], env)
            self.assertIn("filme.mp4", res.stdout)
            res = self._run("cao-video", ["pausa"], env)
            self.assertIn("pausa", res.stdout)
            res = self._run("cao-video", ["a-tocar"], env)
            self.assertIn("pausa", res.stdout)
            res = self._run("cao-video", ["continuar"], env)
            self.assertIn("continuar", res.stdout)
            res = self._run("cao-video", ["parar"], env)
            self.assertIn("Parado", res.stdout)
            res = self._run("cao-video", ["a-tocar"], env)
            self.assertIn("parado", res.stdout)
            self.assertIn("filme.mp4", registo.read_text())
            res = self._run("cao-video", ["miniatura", "2"],
                            env)
            self.assertEqual(res.returncode, 0, res.stdout)
            self.assertTrue(
                (pasta / "filme-miniatura.png").is_file())
            res = self._run("cao-video", ["miniatura", "2"],
                            env)
            self.assertEqual(res.returncode, 1)  # ja existe
            res = self._run("cao-video", ["nota"], env)
            self.assertIn("DRM", res.stdout)

    def _epub(self, path, encriptado=False):
        import zipfile
        with zipfile.ZipFile(path, "w") as zf:
            zf.writestr("mimetype", "application/epub+zip")
            zf.writestr(
                "META-INF/container.xml",
                '<?xml version="1.0"?><container '
                'xmlns="urn:oasis:names:tc:opendocument:'
                'xmlns:container"><rootfiles><rootfile '
                'full-path="OEBPS/content.opf"/></rootfiles>'
                '</container>')
            if encriptado:
                zf.writestr("META-INF/encryption.xml",
                            "<encryption/>")
            zf.writestr(
                "OEBPS/content.opf",
                '<?xml version="1.0"?><package '
                'xmlns="http://www.idpf.org/2007/opf">'
                '<metadata '
                'xmlns:dc="http://purl.org/dc/elements/1.1/">'
                '<dc:title>A Viagem</dc:title>'
                '<dc:creator>Miguel</dc:creator>'
                '<dc:language>pt</dc:language></metadata>'
                '<manifest>'
                '<item id="c1" href="cap1.xhtml"/>'
                '<item id="c2" href="cap2.xhtml"/>'
                '</manifest><spine>'
                '<itemref idref="c1"/><itemref idref="c2"/>'
                '</spine></package>')
            zf.writestr(
                "OEBPS/cap1.xhtml",
                "<html><head><title>x</title></head><body>"
                "<h1>Capitulo Um</h1>"
                "<p>O barco partiu ao amanhecer.</p>"
                "<script>segredo()</script></body></html>")
            zf.writestr(
                "OEBPS/cap2.xhtml",
                "<html><body><h1>Capitulo Dois</h1>"
                "<p>O barco chegou a ilha.</p>"
                "</body></html>")

    def test_livro_epub_txt_progresso_drm(self):
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            pasta = tmp / "Livros"
            pasta.mkdir()
            self._epub(pasta / "viagem.epub")
            self._epub(pasta / "fechado.epub",
                       encriptado=True)
            (pasta / "notas.txt").write_text(
                "# Primeira\nlinha um\nlinha dois\n"
                "# Segunda\nfim\n", encoding="utf-8")
            env = {"CAO_LIVRO_PASTA": str(pasta),
                   "CAO_LIVRO_DIR": str(tmp / "dados")}
            res = self._run("cao-livro", ["listar"], env)
            self.assertIn("viagem", res.stdout)
            self.assertIn("epub", res.stdout)
            res = self._run("cao-livro",
                            ["info", str(pasta / "viagem.epub")],
                            env)
            self.assertIn("A Viagem", res.stdout)
            self.assertIn("Autor: Miguel", res.stdout)
            self.assertIn("Capitulos: 2", res.stdout)
            res = self._run(
                "cao-livro",
                ["capitulos", str(pasta / "viagem.epub")], env)
            self.assertIn("Capitulo Um", res.stdout)
            self.assertIn("Capitulo Dois", res.stdout)
            res = self._run(
                "cao-livro",
                ["ler", str(pasta / "viagem.epub"),
                 "--capitulo", "2"], env)
            self.assertIn("chegou a ilha", res.stdout)
            self.assertNotIn("segredo", res.stdout)
            res = self._run(
                "cao-livro",
                ["procurar", str(pasta / "viagem.epub"),
                 "barco"], env)
            self.assertEqual(
                res.stdout.count("barco"), 2, res.stdout)
            # Progresso guardado pelo ler + retomar.
            res = self._run(
                "cao-livro",
                ["progresso", str(pasta / "viagem.epub")], env)
            self.assertIn("Capitulo 2", res.stdout)
            res = self._run(
                "cao-livro",
                ["ler", str(pasta / "viagem.epub"),
                 "--retomar"], env)
            self.assertIn("Capitulo 2/2", res.stdout)
            # DRM recusado com aviso honesto.
            res = self._run(
                "cao-livro",
                ["info", str(pasta / "fechado.epub")], env)
            self.assertEqual(res.returncode, 1)
            self.assertIn("DRM", res.stdout)
            # txt com secoes markdown.
            res = self._run(
                "cao-livro",
                ["capitulos", str(pasta / "notas.txt")], env)
            self.assertIn("Primeira", res.stdout)
            self.assertIn("Segunda", res.stdout)
            res = self._run("cao-livro", ["nota"], env)
            self.assertIn("sem DRM", res.stdout)

    def test_calculadora_segura_grafica_historico(self):
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            env = {"CAO_CALCULADORA_DIR": tmp}
            res = self._run("cao-calculadora",
                            ["calcular", "2+3*4^2"], env)
            self.assertEqual(res.stdout.strip(), "50")
            res = self._run("cao-calculadora",
                            ["calcular", "sin(90)", "--graus"],
                            env)
            self.assertEqual(res.stdout.strip(), "1")
            res = self._run("cao-calculadora",
                            ["calcular", "sqrt(16)+fact(5)"],
                            env)
            self.assertEqual(res.stdout.strip(), "124")
            res = self._run("cao-calculadora",
                            ["calcular", "1/0"], env)
            self.assertEqual(res.returncode, 1)
            self.assertIn("zero", res.stdout)
            # Sem eval: codigo arbitrario recusado.
            for mau in ("__import__('os')", "x.__class__",
                        "[1,2][0]", "open('/etc/passwd')"):
                res = self._run("cao-calculadora",
                                ["calcular", mau], env)
                self.assertEqual(res.returncode, 1, mau)
            res = self._run("cao-calculadora",
                            ["grafica", "x**2", "--de", "-2",
                             "--ate", "2", "--pontos", "5"],
                            env)
            linhas = res.stdout.strip().splitlines()
            self.assertEqual(linhas[0], "-2\t4")
            self.assertEqual(linhas[2], "0\t0")
            self.assertEqual(linhas[-1], "2\t4")
            res = self._run("cao-calculadora",
                            ["grafica", "sqrt(x)", "--de", "-1",
                             "--ate", "1", "--pontos", "3"],
                            env)
            self.assertIn("-1\t-", res.stdout)  # dominio
            res = self._run("cao-calculadora",
                            ["tabela", "2*x", "--de", "0",
                             "--ate", "2", "--passo", "1"],
                            env)
            self.assertIn("2\t4", res.stdout)
            res = self._run("cao-calculadora",
                            ["historico"], env)
            self.assertIn("2+3*4^2 = 50", res.stdout)
            res = self._run("cao-calculadora",
                            ["historico", "--limpar"], env)
            self.assertIn("limpo", res.stdout)
            res = self._run("cao-calculadora", ["nota"], env)
            self.assertIn("sem", res.stdout)
            self.assertIn("simbolico", res.stdout)

    def test_conversor_unidades_moeda_offline(self):
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            env = {"CAO_CONVERSOR_DIR": tmp}
            res = self._run("cao-conversor",
                            ["converter", "1", "milha", "m"],
                            env)
            self.assertIn("1609.344", res.stdout)
            res = self._run("cao-conversor",
                            ["converter", "100", "c", "f"], env)
            self.assertIn("212", res.stdout)
            res = self._run("cao-conversor",
                            ["converter", "1", "gib", "gb"], env)
            self.assertIn("1.0737418", res.stdout)
            res = self._run("cao-conversor",
                            ["converter", "1", "kg", "km"], env)
            self.assertEqual(res.returncode, 1)
            self.assertIn("Nao da", res.stdout)
            res = self._run("cao-conversor",
                            ["unidades", "comprimento"], env)
            self.assertIn("milha", res.stdout)
            # Moeda: referencia offline identificada.
            res = self._run("cao-conversor",
                            ["moeda", "50", "EUR", "USD"], env)
            self.assertIn("54 USD", res.stdout)
            self.assertIn("referencia", res.stdout)
            self.assertIn("offline", res.stdout)
            # Taxa propria tem prioridade + inversa.
            res = self._run("cao-conversor",
                            ["taxa-definir", "EUR", "USD",
                             "2"], env)
            self.assertIn("Guardada", res.stdout)
            res = self._run("cao-conversor",
                            ["moeda", "50", "EUR", "USD"], env)
            self.assertIn("100 USD", res.stdout)
            self.assertIn("a tua taxa", res.stdout)
            res = self._run("cao-conversor",
                            ["moeda", "100", "USD", "EUR"], env)
            self.assertIn("50 EUR", res.stdout)
            res = self._run("cao-conversor", ["taxas"], env)
            self.assertIn("NAO e tempo real", res.stdout)
            self.assertIn("EUR->USD", res.stdout)
            res = self._run("cao-conversor",
                            ["taxa-remover", "EUR", "USD"], env)
            self.assertIn("Removida", res.stdout)
            res = self._run("cao-conversor",
                            ["moeda", "50", "EUR", "USD"], env)
            self.assertIn("54 USD", res.stdout)
            res = self._run("cao-conversor", ["nota"], env)
            self.assertIn("OFFLINE", res.stdout)
            self.assertIn("NAO em tempo", res.stdout)


class Phase27CodigoGitMarkdownQrTests(unittest.TestCase):
    """Fase 27: codigo, Git, Markdown, QR.

    Inclui auditoria das fases 26 (video/livros/
    calculadora/conversor) e 22 (calendario/notas/
    terminal/touchpad) apos o bump 2.5/27.
    """

    BIN = OS_IMAGE / "config/rootfs-overlay/usr/local/bin"

    def _run(self, cli, args, env=None, entrada=None):
        import os
        import subprocess
        import sys
        full = dict(os.environ)
        full.update(env or {})
        return subprocess.run(
            [sys.executable, str(self.BIN / cli)] + args,
            capture_output=True, text=True, env=full,
            input=entrada, timeout=60)

    def test_phase27_markers_version_icons_audit26_22(self):
        shell = SHELL.read_text()
        for marker in ("app_codigo", "app_git",
                       "app_markdown", "app_qr",
                       "cao-codigo", "cao-git",
                       "cao-markdown", "cao-qr",
                       '"codigo"', '"git"', '"markdown"',
                       '"qr"', "_codigo_pendente",
                       "_markdown_pendente",
                       "realce de sintaxe",
                       "Sem push/pull",
                       "Pré-visualizar",
                       "nunca aberto sozinho",
                       # auditoria fase 26
                       "app_video", "app_livros",
                       "app_conversor", "app_calculadora",
                       "cao-video", "cao-livro",
                       "cao-calculadora", "cao-conversor",
                       # auditoria fase 22
                       "app_calendario", "cao-calendario",
                       "cao-notas", "cao-terminal",
                       "cao-touchpad"):
            self.assertIn(marker, shell, marker)
        for cli, markers in (
                ("cao-codigo",
                 ("tokenizar", "palavra-chave",
                  "MAX_BYTES", "binario", "Sem IDE")),
                ("cao-git",
                 ("porcelain", "confirmar", "identidade",
                  "Sem push/pull", "CAO_GIT_BIN")),
                ("cao-markdown",
                 ("html.escape", "javascript",
                  "markdown_para_html", "mailto")),
                ("cao-qr",
                 ("TABELA_M", "gerar_matriz", "_rs_resto",
                  "213", "zbarimg", "sem camara"))):
            text = (self.BIN / cli).read_text()
            for marker in markers:
                self.assertIn(marker, text, f"{cli}: {marker}")
        setup = (OS_IMAGE / "config/chroot-setup.sh").read_text()
        for marker in ("cao-codigo", "cao-git",
                       "cao-markdown", "cao-qr",
                       "cao-video", "cao-conversor",
                       "cao-calendario"):
            self.assertIn(marker, setup)
        packages = (OS_IMAGE / "config/packages.txt").read_text()
        self.assertIn("Fase 27", packages)
        self.assertIn("\ngit\n", packages)
        self.assertIn("zbar-tools", packages)
        manifest = json.loads((OS_IMAGE / "VERSION.json")
                              .read_text())
        self.assertEqual((manifest["version"],
                          manifest["build"]), ("27.12.5", 74))
        self.assertIn("Fase 30", manifest["description"])
        for palavra in ("desenho", "mapamental",
                        "cartoes", "tradutor", "offline"):
            self.assertIn(palavra, manifest["description"])
        release = (OS_IMAGE / "config/rootfs-overlay/etc/"
                   "cao-os-release").read_text()
        self.assertIn("VERSION=4.0", release)
        self.assertIn("BUILD=42", release)
        readme = (OS_IMAGE / "README.md").read_text()
        self.assertIn("Fase 27 (2.5 build 27)", readme)
        self.assertIn("Fase 26 (2.4 build 26)", readme)
        self.assertIn("Fase 22", readme)
        from importlib.machinery import SourceFileLoader
        import importlib.util
        spec = importlib.util.spec_from_loader(
            "make_icons27", SourceFileLoader(
                "make_icons27",
                str(OS_IMAGE / "config/make-icons.py")))
        gen = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(gen)
        self.assertEqual(len(gen.ICONS), 96)
        for icon in ("codigo", "git", "markdown", "qr",
                     "video-app", "conversor", "calendario"):
            self.assertIn(icon, gen.ICONS)

    def test_codigo_realce_guardar_procurar_binario(self):
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            fonte = tmp / "ola.py"
            fonte.write_text(
                "# comentario\n"
                "def saudar(nome):\n"
                "    return f'Ola {nome}' + str(42)\n")
            res = self._run("cao-codigo",
                            ["destacar", str(fonte)])
            self.assertEqual(res.returncode, 0, res.stdout)
            self.assertIn("comentario\t1\t1", res.stdout)
            self.assertIn("palavra-chave\t2\t1\tdef",
                          res.stdout)
            self.assertIn("funcao\t2\t5\tsaudar", res.stdout)
            self.assertIn("numero", res.stdout)
            res = self._run("cao-codigo",
                            ["procurar", str(fonte), "saudar"])
            self.assertIn("2: def saudar", res.stdout)
            res = self._run("cao-codigo",
                            ["contar", str(fonte)])
            self.assertIn("linguagem: python", res.stdout)
            # guardar: nao sobrescreve sem --sobrescrever
            res = self._run("cao-codigo",
                            ["guardar", str(fonte)],
                            entrada="x = 1\n")
            self.assertEqual(res.returncode, 1)
            self.assertIn("sobrescrever", res.stdout)
            res = self._run("cao-codigo",
                            ["guardar", str(fonte),
                             "--sobrescrever"],
                            entrada="x = 1\n")
            self.assertIn("Guardado", res.stdout)
            self.assertEqual(fonte.read_text(), "x = 1\n")
            # binario recusado
            binario = tmp / "a.py"
            binario.write_bytes(b"\x00\x01\x02")
            res = self._run("cao-codigo",
                            ["ler", str(binario)])
            self.assertEqual(res.returncode, 1)
            self.assertIn("binario", res.stdout)
            res = self._run("cao-codigo", ["nota"])
            self.assertIn("sem", res.stdout)
            self.assertIn("autocomplete", res.stdout)

    def test_git_real_local_sem_push(self):
        import shutil
        import tempfile
        if shutil.which("git") is None:
            self.skipTest("git nao instalado nesta maquina")
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp) / "projeto"
            res = self._run("cao-git", ["iniciar", str(repo)])
            self.assertEqual(res.returncode, 0, res.stdout)
            (repo / "ola.txt").write_text("ola\n")
            res = self._run("cao-git",
                            ["estado", str(repo)])
            self.assertIn("ola.txt", res.stdout)
            # confirmar sem preparar: recusado
            res = self._run("cao-git",
                            ["confirmar", str(repo), "x"])
            self.assertEqual(res.returncode, 1)
            self.assertIn("Nada preparado", res.stdout)
            res = self._run("cao-git",
                            ["adicionar", str(repo), "--todos"])
            self.assertIn("ola.txt", res.stdout)
            # sem identidade: recusado, nao inventa autor
            res = self._run("cao-git",
                            ["confirmar", str(repo), "ola"],
                            env={"HOME": tmp,
                                 "GIT_CONFIG_NOSYSTEM": "1"})
            self.assertEqual(res.returncode, 1)
            self.assertIn("identidade", res.stdout)
            res = self._run("cao-git",
                            ["identidade", str(repo),
                             "Miguel Teste",
                             "miguel@exemplo.pt"])
            self.assertIn("LOCAL", res.stdout)
            res = self._run("cao-git",
                            ["confirmar", str(repo),
                             "primeiro commit"])
            self.assertEqual(res.returncode, 0, res.stdout)
            res = self._run("cao-git",
                            ["registos", str(repo)])
            self.assertIn("primeiro commit", res.stdout)
            self.assertIn("Miguel Teste", res.stdout)
            res = self._run("cao-git", ["ramos", str(repo)])
            self.assertIn("*", res.stdout)
            (repo / "ola.txt").write_text("ola mundo\n")
            res = self._run("cao-git",
                            ["diferencas", str(repo)])
            self.assertIn("ola mundo", res.stdout)
            res = self._run("cao-git",
                            ["estado", str(Path(tmp))])
            self.assertEqual(res.returncode, 1)
            self.assertIn("nao e um repositorio", res.stdout)
            res = self._run("cao-git", ["nota"])
            self.assertIn("Sem push/pull", res.stdout)

    def test_markdown_html_seguro(self):
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            doc = tmp / "notas.md"
            doc.write_text(
                "# Titulo\n\n"
                "Texto **forte** e `codigo`.\n\n"
                "- um\n- dois\n\n"
                "<script>alert(1)</script>\n\n"
                "[mau](javascript:alert(1)) "
                "[bom](https://exemplo.pt)\n\n"
                "```\n<b>nao e html</b>\n```\n")
            res = self._run("cao-markdown",
                            ["converter", str(doc)])
            self.assertEqual(res.returncode, 0, res.stdout)
            self.assertIn("<h1>Titulo</h1>", res.stdout)
            self.assertIn("<strong>forte</strong>",
                          res.stdout)
            self.assertIn("&lt;script&gt;", res.stdout)
            self.assertNotIn("<script>", res.stdout)
            self.assertNotIn('href="javascript:',
                             res.stdout)
            self.assertIn('href="https://exemplo.pt"',
                          res.stdout)
            self.assertIn("&lt;b&gt;nao e html", res.stdout)
            saida = tmp / "notas.html"
            res = self._run("cao-markdown",
                            ["converter", str(doc),
                             "--saida", str(saida)])
            self.assertIn("HTML guardado", res.stdout)
            res = self._run("cao-markdown",
                            ["converter", str(doc),
                             "--saida", str(saida)])
            self.assertEqual(res.returncode, 1)
            res = self._run("cao-markdown",
                            ["estrutura", str(doc)])
            self.assertIn("Titulo", res.stdout)
            res = self._run("cao-markdown", ["nota"])
            self.assertIn("escapado", res.stdout)

    def test_qr_gerar_matriz_limite_leitor(self):
        import stat
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            png = tmp / "qr.png"
            res = self._run("cao-qr",
                            ["gerar", "https://exemplo.pt/cao",
                             "--saida", str(png)])
            self.assertEqual(res.returncode, 0, res.stdout)
            self.assertIn("versao 2-M", res.stdout)
            self.assertTrue(png.read_bytes()
                            .startswith(b"\x89PNG"))
            # nao sobrescreve sem --sobrescrever
            res = self._run("cao-qr",
                            ["gerar", "ola",
                             "--saida", str(png)])
            self.assertEqual(res.returncode, 1)
            # matriz: finders nos cantos
            res = self._run("cao-qr", ["matriz", "Ola"])
            self.assertIn("versao 1-M", res.stdout)
            self.assertIn("██████", res.stdout)
            # limite honesto: 214 bytes recusado
            res = self._run("cao-qr",
                            ["gerar", "x" * 214,
                             "--saida", str(tmp / "g.png")])
            self.assertEqual(res.returncode, 1)
            self.assertIn("213", res.stdout)
            self.assertFalse((tmp / "g.png").exists())
            # fronteira 213 aceite (versao 10)
            res = self._run("cao-qr",
                            ["gerar", "x" * 213,
                             "--saida", str(tmp / "g.png")])
            self.assertEqual(res.returncode, 0, res.stdout)
            self.assertIn("versao 10-M", res.stdout)
            # leitor ausente: honesto, gerar continua
            res = self._run(
                "cao-qr", ["ler", str(png)],
                env={"CAO_QR_ZBAR": "/nao/existe/zbarimg"})
            self.assertEqual(res.returncode, 1)
            self.assertIn("zbar", res.stdout)
            # leitor falso: conteudo mostrado, nao aberto
            falso = tmp / "zbarimg"
            falso.write_text("#!/bin/sh\n"
                             "echo 'https://exemplo.pt/cao'\n")
            falso.chmod(falso.stat().st_mode | stat.S_IEXEC)
            res = self._run("cao-qr", ["ler", str(png)],
                            env={"CAO_QR_ZBAR": str(falso)})
            self.assertEqual(res.returncode, 0, res.stdout)
            self.assertIn("NAO foi aberto", res.stdout)
            self.assertIn("https://exemplo.pt/cao",
                          res.stdout)
            res = self._run("cao-qr", ["nota"])
            self.assertIn("sem camara", res.stdout)


class Phase28DesenhoMapaCartoesTradutorTests(unittest.TestCase):
    """Fase 28: desenho, mapa mental, cartoes, tradutor.

    Inclui auditoria das fases 27 (codigo/git/markdown/qr)
    e 22 (calendario/notas/terminal/touchpad) apos o
    bump 2.6/28.
    """

    BIN = OS_IMAGE / "config/rootfs-overlay/usr/local/bin"

    def _run(self, cli, args, env=None):
        import os
        import subprocess
        import sys
        full = dict(os.environ)
        full.update(env or {})
        return subprocess.run(
            [sys.executable, str(self.BIN / cli)] + args,
            capture_output=True, text=True, env=full,
            timeout=60)

    def test_phase28_markers_version_icons_audit27_22(self):
        shell = SHELL.read_text()
        for marker in ("app_desenho", "app_mapamental",
                       "app_cartoes", "app_tradutor",
                       "cao-desenho", "cao-mapamental",
                       "cao-cartoes", "cao-tradutor",
                       '"desenho"', '"mapamental"',
                       '"cartoes"', '"tradutor"',
                       "sem camadas",
                       "Shift+clique",
                       "caixas de",
                       "não é tradução fluente",
                       # auditoria fase 27
                       "app_codigo", "app_git",
                       "app_markdown", "app_qr",
                       "cao-codigo", "cao-git",
                       "cao-markdown", "cao-qr",
                       # auditoria fase 22
                       "app_calendario", "cao-calendario",
                       "cao-notas", "cao-terminal",
                       "cao-touchpad"):
            self.assertIn(marker, shell, marker)
        for cli, markers in (
                ("cao-desenho",
                 ("renderizar", "MAX_LADO", "sem camadas",
                  "tracos")),
                ("cao-mapamental",
                 ("CAO_MAPA_FICHEIRO", "html.escape",
                  "sem colaboracao", "exportar")),
                ("cao-cartoes",
                 ("INTERVALOS", "Leitner",
                  "CAO_CARTOES_FICHEIRO", "naosei")),
                ("cao-tradutor",
                 ("DICONARIO_PT_EN", "sem gramatica",
                  "nunca", "CAO_TRADUTOR_FICHEIRO"))):
            text = (self.BIN / cli).read_text()
            for marker in markers:
                self.assertIn(marker, text, f"{cli}: {marker}")
        setup = (OS_IMAGE / "config/chroot-setup.sh").read_text()
        for marker in ("cao-desenho", "cao-mapamental",
                       "cao-cartoes", "cao-tradutor",
                       "cao-codigo", "cao-qr",
                       "cao-calendario"):
            self.assertIn(marker, setup)
        packages = (OS_IMAGE / "config/packages.txt").read_text()
        self.assertIn("Fase 28", packages)
        manifest = json.loads((OS_IMAGE / "VERSION.json")
                              .read_text())
        self.assertEqual((manifest["version"],
                          manifest["build"]), ("27.12.5", 74))
        self.assertIn("Fase 30", manifest["description"])
        for palavra in ("desenho", "mapamental", "cartoes",
                        "tradutor", "offline"):
            self.assertIn(palavra, manifest["description"])
        release = (OS_IMAGE / "config/rootfs-overlay/etc/"
                   "cao-os-release").read_text()
        self.assertIn("VERSION=4.0", release)
        self.assertIn("BUILD=42", release)
        readme = (OS_IMAGE / "README.md").read_text()
        self.assertIn("Fase 28 (2.6 build 28)", readme)
        self.assertIn("Fase 27 (2.5 build 27)", readme)
        self.assertIn("Fase 22", readme)
        from importlib.machinery import SourceFileLoader
        import importlib.util
        spec = importlib.util.spec_from_loader(
            "make_icons28", SourceFileLoader(
                "make_icons28",
                str(OS_IMAGE / "config/make-icons.py")))
        gen = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(gen)
        self.assertEqual(len(gen.ICONS), 96)
        for icon in ("desenho", "mapamental", "cartoes",
                     "tradutor", "codigo", "qr",
                     "calendario"):
            self.assertIn(icon, gen.ICONS)

    def test_desenho_tracos_png_info_limites(self):
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            dados = tmp / "tracos.json"
            dados.write_text(json.dumps({
                "largura": 200, "altura": 120,
                "fundo": "#ffffff",
                "tracos": [{"cor": "#e03131",
                            "espessura": 5,
                            "pontos": [[10, 10], [100, 60],
                                       [190, 10]]}],
                "formas": [{"tipo": "elipse",
                            "cor": "#1971c2",
                            "espessura": 3,
                            "caixa": [60, 30, 140, 100]}]}))
            png = tmp / "desenho.png"
            res = self._run("cao-desenho",
                            ["tracos", str(dados), str(png)])
            self.assertEqual(res.returncode, 0, res.stdout)
            self.assertTrue(png.read_bytes()
                            .startswith(b"\x89PNG"))
            # nao sobrescreve sem --sobrescrever
            res = self._run("cao-desenho",
                            ["tracos", str(dados), str(png)])
            self.assertEqual(res.returncode, 1)
            res = self._run("cao-desenho",
                            ["info", str(png)])
            self.assertIn("200x120", res.stdout)
            self.assertIn("PNG", res.stdout)
            # tela nova + limites honestos
            res = self._run("cao-desenho",
                            ["novo", str(tmp / "t.png"),
                             "--largura", "64",
                             "--altura", "64"])
            self.assertEqual(res.returncode, 0, res.stdout)
            res = self._run("cao-desenho",
                            ["novo", str(tmp / "g.png"),
                             "--largura", "99999"])
            self.assertEqual(res.returncode, 1)
            res = self._run("cao-desenho",
                            ["info", str(dados)])
            self.assertEqual(res.returncode, 1)
            res = self._run("cao-desenho", ["nota"])
            self.assertIn("sem camadas", res.stdout)

    def test_mapamental_nos_ligacoes_svg(self):
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            env = {"CAO_MAPA_FICHEIRO": str(Path(tmp) / "m.json")}
            res = self._run("cao-mapamental",
                            ["adicionar", "C_A OS"], env)
            self.assertIn("n1", res.stdout)
            res = self._run("cao-mapamental",
                            ["adicionar", "Desenho",
                             "--pai", "n1"], env)
            self.assertIn("n2", res.stdout)
            self._run("cao-mapamental",
                      ["adicionar", "<script>x</script>"], env)
            res = self._run("cao-mapamental", ["texto"], env)
            self.assertIn("- C_A OS", res.stdout)
            self.assertIn("  - Desenho", res.stdout)
            # ligacao repetida e a si proprio recusadas
            res = self._run("cao-mapamental",
                            ["ligar", "n1", "n2"], env)
            self.assertEqual(res.returncode, 1)
            res = self._run("cao-mapamental",
                            ["ligar", "n1", "n1"], env)
            self.assertEqual(res.returncode, 1)
            res = self._run("cao-mapamental",
                            ["ligar", "n2", "n3"], env)
            self.assertEqual(res.returncode, 0, res.stdout)
            svg = Path(tmp) / "mapa.svg"
            res = self._run("cao-mapamental",
                            ["exportar", str(svg)], env)
            self.assertEqual(res.returncode, 0, res.stdout)
            texto_svg = svg.read_text()
            self.assertIn("&lt;script&gt;", texto_svg)
            self.assertNotIn("<script>", texto_svg)
            res = self._run("cao-mapamental",
                            ["remover", "n3"], env)
            self.assertIn("Removido", res.stdout)
            res = self._run("cao-mapamental", ["listar"], env)
            self.assertNotIn("n3", res.stdout)
            res = self._run("cao-mapamental", ["nota"], env)
            self.assertIn("sem colaboracao", res.stdout)

    def test_cartoes_leitner_importar(self):
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            env = {"CAO_CARTOES_FICHEIRO":
                   str(Path(tmp) / "c.json")}
            res = self._run("cao-cartoes",
                            ["adicionar", "Capital?",
                             "Lisboa", "--baralho",
                             "Geografia"], env)
            self.assertIn("c1", res.stdout)
            tsv = Path(tmp) / "importar.tsv"
            tsv.write_text("7x8?\t56\nlinha sem tab\n"
                           "Planeta vermelho?\tMarte\n")
            res = self._run("cao-cartoes",
                            ["importar", str(tsv)], env)
            self.assertIn("Importados 2", res.stdout)
            res = self._run("cao-cartoes", ["estudar"], env)
            self.assertIn("Capital?", res.stdout)
            self.assertIn("3 para rever", res.stdout)
            # sei: caixa 1, proxima = hoje+1
            res = self._run("cao-cartoes",
                            ["avaliar", "c1", "sei",
                             "--hoje", "2026-12-17"], env)
            self.assertIn("caixa 1", res.stdout)
            self.assertIn("2026-12-18", res.stdout)
            # sei outra vez: caixa 2, +2 dias
            res = self._run("cao-cartoes",
                            ["avaliar", "c1", "sei",
                             "--hoje", "2026-12-18"], env)
            self.assertIn("caixa 2", res.stdout)
            self.assertIn("2026-12-20", res.stdout)
            # falhar: volta a caixa 0, hoje
            res = self._run("cao-cartoes",
                            ["avaliar", "c1", "naosei",
                             "--hoje", "2026-12-20"], env)
            self.assertIn("caixa 0", res.stdout)
            self.assertIn("2026-12-20", res.stdout)
            res = self._run("cao-cartoes",
                            ["estatisticas"], env)
            self.assertIn("cartoes: 3", res.stdout)
            res = self._run("cao-cartoes",
                            ["avaliar", "c99", "sei"], env)
            self.assertEqual(res.returncode, 1)
            res = self._run("cao-cartoes", ["nota"], env)
            self.assertIn("Leitner", res.stdout)

    def test_tradutor_dicionario_honesto_pessoal(self):
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            env = {"CAO_TRADUTOR_FICHEIRO":
                   str(Path(tmp) / "t.json")}
            res = self._run("cao-tradutor", ["estado"], env)
            self.assertIn("dicionario", res.stdout)
            res = self._run(
                "cao-tradutor",
                ["traduzir", "Bom dia! Obrigado, amigo."], env)
            self.assertIn("Good morning", res.stdout)
            self.assertIn("Thank you", res.stdout)
            self.assertIn("friend", res.stdout)
            # desconhecida marcada, nunca inventada
            res = self._run("cao-tradutor",
                            ["traduzir", "xyzzy casa"], env)
            self.assertIn("[xyzzy?]", res.stdout)
            self.assertIn("house", res.stdout)
            # sentido inverso
            res = self._run("cao-tradutor",
                            ["traduzir", "good morning",
                             "my friend", "--de", "en"], env)
            self.assertIn("bom dia", res.stdout)
            self.assertIn("meu amigo", res.stdout)
            # palavra pessoal ganha ao dicionario
            self._run("cao-tradutor",
                      ["adicionar", "casa", "home"], env)
            res = self._run("cao-tradutor",
                            ["traduzir", "casa"], env)
            self.assertIn("home", res.stdout)
            res = self._run("cao-tradutor",
                            ["procurar", "cas"], env)
            self.assertIn("casa = home", res.stdout)
            res = self._run("cao-tradutor", ["nota"], env)
            self.assertIn("nao e traducao fluente",
                          res.stdout)
            self.assertIn("sem gramatica", res.stdout)

    def test_phase29_markers_version_icons_audit28_22(self):
        shell = SHELL.read_text()
        for marker in ("app_jogos", "cao-minijogos",
                       '"jogos"', "Campo minado", "2048",
                       "Snake", "bandeira",
                       # Sobre polida (fase 29)
                       "Tempo ligado", "Arquitetura",
                       "Nome do PC", "Copiar",
                       "Partilhar estas informações",
                       # auditoria fase 28
                       "app_desenho", "app_mapamental",
                       "app_cartoes", "app_tradutor",
                       "cao-desenho", "cao-tradutor",
                       # auditoria fase 22
                       "app_calendario", "cao-calendario",
                       "cao-notas", "cao-terminal",
                       "cao-touchpad"):
            self.assertIn(marker, shell, marker)
        cli = (self.BIN / "cao-minijogos").read_text()
        for marker in ("snake_passo", "campo_tabuleiro",
                       "campo_revelar", "jogo2048_mover",
                       "CAO_MINIJOGOS_FICHEIRO",
                       "sem multiplayer"):
            self.assertIn(marker, cli, marker)
        setup = (OS_IMAGE / "config/chroot-setup.sh").read_text()
        for marker in ("cao-minijogos", "cao-desenho",
                       "cao-calendario"):
            self.assertIn(marker, setup)
        packages = (OS_IMAGE / "config/packages.txt").read_text()
        self.assertIn("Fase 29", packages)
        manifest = json.loads((OS_IMAGE / "VERSION.json")
                              .read_text())
        self.assertEqual((manifest["version"],
                          manifest["build"]), ("27.12.5", 74))
        self.assertIn("Fase 30", manifest["description"])
        for palavra in ("snake", "campo", "2048", "sobre",
                        "desenho", "tradutor", "offline"):
            self.assertIn(palavra, manifest["description"])
        release = (OS_IMAGE / "config/rootfs-overlay/etc/"
                   "cao-os-release").read_text()
        self.assertIn("VERSION=4.0", release)
        self.assertIn("BUILD=42", release)
        readme = (OS_IMAGE / "README.md").read_text()
        self.assertIn("Fase 29 (2.7 build 29)", readme)
        self.assertIn("Fase 28 (2.6 build 28)", readme)
        self.assertIn("Fase 22", readme)
        from importlib.machinery import SourceFileLoader
        import importlib.util
        spec = importlib.util.spec_from_loader(
            "make_icons29", SourceFileLoader(
                "make_icons29",
                str(OS_IMAGE / "config/make-icons.py")))
        gen = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(gen)
        self.assertEqual(len(gen.ICONS), 96)
        for icon in ("jogos", "desenho", "tradutor",
                     "calendario"):
            self.assertIn(icon, gen.ICONS)

    def test_minijogos_logica_e_recordes(self):
        import importlib.util
        import random
        import tempfile
        from importlib.machinery import SourceFileLoader
        spec = importlib.util.spec_from_loader(
            "mj29", SourceFileLoader(
                "mj29", str(self.BIN / "cao-minijogos")))
        mj = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mj)
        # Snake: anda, come e cresce, parede e corpo matam
        cobra, comeu, morreu = mj.snake_passo(
            [(5, 5), (4, 5), (3, 5)], (1, 0), (6, 5))
        self.assertTrue(comeu and not morreu)
        self.assertEqual(len(cobra), 4)
        cobra, comeu, morreu = mj.snake_passo(
            cobra, (1, 0), (0, 0))
        self.assertEqual(cobra[0], (7, 5))
        self.assertEqual(len(cobra), 4)
        _c, _e, morreu = mj.snake_passo(
            [(19, 5), (18, 5)], (1, 0), (0, 0))
        self.assertTrue(morreu)
        _c, _e, morreu = mj.snake_passo(
            [(5, 5), (5, 6), (4, 6), (4, 5)], (0, 1), (0, 0))
        self.assertTrue(morreu)
        comida = mj.snake_comida([(0, 0)], rng=random.Random(1))
        self.assertNotEqual(comida, (0, 0))
        # Campo: 10 minas, 1o clique e vizinhas seguros
        minas = mj.campo_tabuleiro(seguro=(4, 4),
                                   rng=random.Random(7))
        self.assertEqual(len(minas), 10)
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                self.assertNotIn((4 + dx, 4 + dy), minas)
        self.assertEqual(mj.campo_revelar(minas, 4, 4)
                         & minas, set())
        mina = next(iter(minas))
        self.assertEqual(mj.campo_revelar(minas, *mina), set())
        self.assertEqual(
            mj.campo_numero({(0, 0), (2, 2)}, 1, 1), 2)
        # 2048: fusao nas direcoes, sem fundir 2x a mesma peca
        g = [[2, 2, 2, 2], [0, 0, 0, 0],
             [4, 0, 4, 0], [2, 4, 8, 16]]
        nova, pontos, mudou = mj.jogo2048_mover(g, "esquerda")
        self.assertEqual(nova[0], [4, 4, 0, 0])
        self.assertEqual(nova[2], [8, 0, 0, 0])
        self.assertEqual(pontos, 16)
        self.assertTrue(mudou)
        nova, pontos, _m = mj.jogo2048_mover(g, "direita")
        self.assertEqual(nova[0], [0, 0, 4, 4])
        nova, _p, _m = mj.jogo2048_mover(
            [[2, 0, 0, 0], [2, 0, 0, 0],
             [0, 0, 0, 0], [0, 0, 0, 0]], "cima")
        self.assertEqual(nova[0][0], 4)
        nova, _p, _m = mj.jogo2048_mover(
            [[2, 0, 0, 0], [2, 0, 0, 0],
             [0, 0, 0, 0], [0, 0, 0, 0]], "baixo")
        self.assertEqual(nova[3][0], 4)
        cheio = [[2, 4, 2, 4], [4, 2, 4, 2],
                 [2, 4, 2, 4], [4, 2, 4, 2]]
        self.assertTrue(mj.jogo2048_fim(cheio))
        self.assertFalse(mj.jogo2048_fim(g))
        # Recordes via CLI: maior ganha, campo menor ganha
        with tempfile.TemporaryDirectory() as tmp:
            env = {"CAO_MINIJOGOS_FICHEIRO":
                   str(Path(tmp) / "r.json")}
            res = self._run("cao-minijogos", ["estado"], env)
            self.assertIn("Snake", res.stdout)
            self.assertIn("2048", res.stdout)
            res = self._run("cao-minijogos",
                            ["recorde", "snake", "12"], env)
            self.assertIn("Novo recorde snake: 12", res.stdout)
            res = self._run("cao-minijogos",
                            ["recorde", "snake", "5"], env)
            self.assertIn("continua 12", res.stdout)
            self._run("cao-minijogos",
                      ["recorde", "campo", "90"], env)
            res = self._run("cao-minijogos",
                            ["recorde", "campo", "60"], env)
            self.assertIn("Novo recorde campo: 60", res.stdout)
            res = self._run("cao-minijogos", ["recordes"], env)
            self.assertIn("snake=12", res.stdout)
            self.assertIn("campo=60", res.stdout)
            res = self._run("cao-minijogos", ["nota"], env)
            self.assertIn("sem multiplayer", res.stdout)
            res = self._run("cao-minijogos",
                            ["recorde", "snake", "-1"], env)
            self.assertEqual(res.returncode, 1)


    def test_phase30_cao_tools(self):
        shell = SHELL.read_text()
        for marker in ("show_tools", "C_A Tools", "cao-tools",
                       "update limpo", "checksum"):
            self.assertIn(marker, shell, marker)
        cli = (self.BIN / "cao-tools").read_text()
        for marker in ("criar-pen", "aplicar", "restaurar",
                       "verificar_iso", "validar_pedido",
                       "nome exato", "SIM", "backup",
                       "preservar", "limpo", "SHA-256"):
            self.assertIn(marker, cli, marker)
        import importlib.util, tempfile
        from importlib.machinery import SourceFileLoader
        spec = importlib.util.spec_from_loader(
            "tools30", SourceFileLoader(
                "tools30", str(self.BIN / "cao-tools")))
        tools = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(tools)
        with tempfile.TemporaryDirectory() as tmp:
            iso = Path(tmp) / "cao.iso"; iso.write_bytes(b"iso-teste")
            digest = tools.sha256_file(iso)
            (Path(tmp) / "SHA256SUMS.txt").write_text(
                f"{digest}  cao.iso\n")
            ok, d, esp = tools.verificar_iso(iso)
            self.assertTrue(ok); self.assertEqual(d, esp)
            (Path(tmp) / "SHA256SUMS.txt").write_text(
                "0" * 64 + "  cao.iso\n")
            ok, _d, _e = tools.verificar_iso(iso)
            self.assertFalse(ok)
            home = Path(tmp) / "home"; home.mkdir()
            (home / "nota.txt").write_text("ola")
            backup = tools.fazer_backup(
                Path(tmp) / "b.tar.gz", str(home))
            destino = Path(tmp) / "repoe"; destino.mkdir()
            tools.restaurar(type("A", (), {
                "backup": str(backup),
                "destino": str(destino)})())
            self.assertTrue(
                (destino / "home" / "nota.txt").exists())
        pedido = tools.validar_pedido(
            {"versao": "2.8", "modo": "preservar"})
        self.assertTrue(pedido["backup"])
        with self.assertRaises(ValueError):
            tools.validar_pedido({"versao": "2.8", "modo": "x"})
        manifest = json.loads((OS_IMAGE / "VERSION.json").read_text())
        self.assertEqual((manifest["version"], manifest["build"]),
                         ("27.12.5", 74))
        readme = (OS_IMAGE / "README.md").read_text()
        self.assertIn("Fase 31 (2.9 build 31)", readme)


class KeyboardLayoutTests(unittest.TestCase):
    """Teclado PT por defeito + botões PT/US (Hora e idioma)."""

    def test_pt_default_and_buttons(self):
        shell = SHELL.read_text()
        for marker in ("KEYBOARD_LAYOUTS", "def keyboard_layout",
                       "def apply_keyboard_layout",
                       'save_cfg("keyboard_layout", layout)',
                       '"Português (PT)"', '"Inglês (US)"',
                       "AltGr+2", "Shift+2"):
            self.assertIn(marker, shell)
        xinitrc = (OS_IMAGE / "config/rootfs-overlay/home/cao/.xinitrc"
                   ).read_text()
        self.assertIn('CAO_KB="pt"', xinitrc)
        self.assertIn("keyboard_layout", xinitrc)
        self.assertIn('setxkbmap "$CAO_KB"', xinitrc)
        packages = (OS_IMAGE / "config/packages.txt").read_text()
        self.assertIn("x11-xkb-utils", packages)


class LocalProfileNameTests(unittest.TestCase):
    """Perfil local genérico; Cao_Atrevido/ADMIN só para o Miguel."""

    def test_generic_default_and_rename(self):
        shell = SHELL.read_text()
        for marker in ("def local_profile_name", '"Utilizador"',
                       'save_cfg("profile_name"',
                       "Nome do perfil local", "Como te chamas?",
                       "if is_admin():"):
            self.assertIn(marker, shell)
        # login já não tem nome/tag fixos
        self.assertNotIn('text="Cao_Atrevido", bg=self.bg_dark', shell)


class JavaTLauncherTests(unittest.TestCase):
    """Java built-in + TLauncher (nao oficial, 1.o clique)."""

    def test_packages_shell_icon_updater(self):
        packages = (OS_IMAGE / "config/packages.txt").read_text()
        self.assertIn("\ndefault-jre\n", packages)
        self.assertIn("\ndefault-jdk-headless\n", packages)
        shell = SHELL.read_text()
        for marker in ('("tlauncher", "T", "TLauncher")',
                       "def app_tlauncher", '"cao-tlauncher"'):
            self.assertIn(marker, shell)
        icons = (OS_IMAGE / "config/make-icons.py").read_text()
        self.assertIn('"tlauncher":', icons)
        self.assertIn("def _t_cubo", icons)
        updater = (OS_IMAGE / "config/rootfs-overlay/usr/local/bin"
                   "/cao-update").read_text()
        for marker in ("cao-tlauncher", "default-jre",
                       "default-jdk-headless", "make-icons.py"):
            self.assertIn(marker, updater)
        manifest = json.loads((OS_IMAGE / "VERSION.json").read_text())
        self.assertEqual((manifest["version"], manifest["build"]),
                         ("27.12.5", 74))

    def test_cli_estado_nota_e_extracao(self):
        import importlib.util
        import tempfile
        import zipfile
        from importlib.machinery import SourceFileLoader
        spec = importlib.util.spec_from_loader(
            "cao_tlauncher", SourceFileLoader(
                "cao_tlauncher",
                str(OS_IMAGE / "config/rootfs-overlay/usr/local/bin"
                    "/cao-tlauncher")))
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        self.assertIn("nao oficial", mod.NOTA)
        self.assertIn("tlaunche" + "r.org", mod.URL)
        self.assertEqual(mod.main(["cao-tlauncher", "nota"]), 0)
        self.assertEqual(mod.main(["cao-tlauncher", "estado"]), 0)
        self.assertEqual(mod.main(["cao-tlauncher", "xpto"]), 2)
        with tempfile.TemporaryDirectory() as tmp:
            mod.DIR = Path(tmp)
            mod.JAR = Path(tmp) / "TLauncher.jar"
            # zip com jar dentro
            pacote = Path(tmp) / "dl.zip"
            with zipfile.ZipFile(pacote, "w") as zf:
                zf.writestr("TLauncher-2.9.jar", b"x" * 200_000)
            self.assertTrue(mod._extrair_jar(pacote))
            self.assertGreater(mod.JAR.stat().st_size, 100_000)
            # jar direto (manifest)
            direto = Path(tmp) / "dl.jar"
            with zipfile.ZipFile(direto, "w") as zf:
                zf.writestr("META-INF/MANIFEST.MF", "Main-Class: X\n")
            self.assertTrue(mod._extrair_jar(direto))
            # lixo recusado
            lixo = Path(tmp) / "lixo"
            lixo.write_bytes(b"<html>nao e jar</html>")
            self.assertFalse(mod._extrair_jar(lixo))
