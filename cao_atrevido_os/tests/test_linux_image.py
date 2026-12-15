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
