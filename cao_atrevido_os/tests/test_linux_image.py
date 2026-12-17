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
