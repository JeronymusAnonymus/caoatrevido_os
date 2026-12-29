import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


class Test271245(unittest.TestCase):
    def test_versao_e_documentacao(self):
        v = json.loads((ROOT / "os-image/VERSION.json").read_text())
        self.assertEqual((v["version"], v["build"]), ("27.12.45", 114))
        u = json.loads((ROOT / "site/updates.json").read_text())
        self.assertEqual(u["atual"], {"versao": "27.12.45", "build": 114})
        self.assertEqual(u["atualizacoes"][0]["versao"], "27.12.45")
        for rel in ("site/atualizacoes.html",
                    "os-image/config/rootfs-overlay/usr/share/cao/atualizacoes.html"):
            self.assertIn('id="versao-27.12.45"', (ROOT / rel).read_text())
        self.assertIn("27.12.45 · build 114",
                      (ROOT / "site/descarregar.html").read_text())

    def test_iso_secure_boot_assinada(self):
        build = (ROOT / "os-image/build.sh").read_text()
        # Sem GRUB EFI unsigned do grub-mkrescue.
        self.assertNotIn("grub-mkrescue -o", build)
        self.assertIn("usr/lib/shim/shimx64.efi.signed", build)
        self.assertIn("x86_64-efi-signed/grubx64.efi.signed", build)
        self.assertIn("EFI/BOOT/BOOTX64.EFI", build)
        self.assertIn("append_partition 2 0xef", build)
        self.assertIn("eltorito-alt-boot", build)
        self.assertIn("sem assinatura PE", build)
        pkgs = (ROOT / "os-image/config/packages.txt").read_text()
        self.assertIn("\nshim-signed\n", pkgs)
        self.assertIn("\ngrub-efi-amd64-signed\n", pkgs)

    def test_instalador_secure_boot(self):
        inst = (ROOT / "os-image/config/rootfs-overlay/usr/local/bin/cao-instalar").read_text()
        self.assertEqual(inst.count("--uefi-secure-boot"), 3)


if __name__ == "__main__":
    unittest.main()
