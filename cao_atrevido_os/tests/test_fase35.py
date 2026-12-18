import os, pathlib, subprocess, tempfile, unittest
BIN = pathlib.Path(__file__).resolve().parents[2] / "os-image/config/rootfs-overlay/usr/local/bin"
ROOT = pathlib.Path(__file__).resolve().parents[2]

def fake_sysfs(base, vid="04e8", pid="6860", produto="Galaxy", serie="ABC123", cls="06", sub="01"):
    d = base / "1-2"; d.mkdir(parents=True)
    (d / "idVendor").write_text(vid); (d / "idProduct").write_text(pid)
    (d / "manufacturer").write_text("Samsung"); (d / "product").write_text(produto)
    (d / "serial").write_text(serie)
    i = d / "1-2:1.0"; i.mkdir()
    (i / "bInterfaceClass").write_text(cls); (i / "bInterfaceSubClass").write_text(sub)
    return base

class Fase35(unittest.TestCase):
    def run_cli(self, args, sysfs, home):
        env = dict(os.environ, CAO_USB_SYSFS=str(sysfs), HOME=str(home))
        return subprocess.run(["python3", str(BIN / "cao-telefone")] + args,
                              capture_output=True, text=True, env=env)
    def test_deteta_android_mtp_e_login(self):
        with tempfile.TemporaryDirectory() as td:
            td = pathlib.Path(td); sysfs = fake_sysfs(td / "usb"); home = td / "home"; home.mkdir()
            r = self.run_cli(["estado"], sysfs, home)
            self.assertIn("Galaxy", r.stdout); self.assertIn("mtp", r.stdout)
            self.assertEqual(self.run_cli(["login", "verificar"], sysfs, home).returncode, 1)
            r = self.run_cli(["login", "registar"], sysfs, home)
            self.assertIn("confiavel registado", r.stdout)
            cfg = (home / ".config/cao/telefone-login.json").read_text()
            self.assertNotIn("ABC123", cfg)  # so hash
            self.assertEqual(self.run_cli(["login", "verificar"], sysfs, home).returncode, 0)
            self.run_cli(["login", "revogar"], sysfs, home)
            self.assertEqual(self.run_cli(["login", "verificar"], sysfs, home).returncode, 1)
    def test_iphone_e_evento_notifica(self):
        with tempfile.TemporaryDirectory() as td:
            td = pathlib.Path(td)
            sysfs = fake_sysfs(td / "usb", vid="05ac", pid="12a8", produto="iPhone")
            home = td / "home"; home.mkdir()
            r = self.run_cli(["evento"], sysfs, home)
            self.assertIn("iPhone", r.stdout)
            notif = (home / ".cache/cao/notifications.json").read_text()
            self.assertIn("Telefone ligado", notif)
    def test_shell_udev_pacotes(self):
        s = (BIN / "cao-shell").read_text()
        self.assertIn("app_telefone", s); self.assertIn("_telefone_confiavel", s)
        self.assertTrue((ROOT / "os-image/config/rootfs-overlay/etc/udev/rules.d/99-cao-telefone.rules").exists())
        pkgs = (ROOT / "os-image/config/packages.txt").read_text()
        for p in ("gvfs-backends", "jmtpfs", "ifuse", "usbmuxd"):
            self.assertIn(p, pkgs)
if __name__ == "__main__":
    unittest.main()
