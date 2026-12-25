import json, os, pathlib, subprocess, sys, tempfile, unittest
R = pathlib.Path(__file__).resolve().parents[2]
BIN = R / "os-image/config/rootfs-overlay/usr/local/bin"

class T(unittest.TestCase):
    def test_autoreparar_real(self):
        with tempfile.TemporaryDirectory() as td:
            home = pathlib.Path(td) / "home"; home.mkdir()
            lock = pathlib.Path(td) / ".X0-lock"; lock.write_text("999999")
            sockdir = pathlib.Path(td) / ".X11-unix"; sockdir.mkdir()
            sock = sockdir / "X0"; sock.write_text("")
            notif = home / ".local/share/cao/notifications.json"
            notif.parent.mkdir(parents=True); notif.write_text("{corrompido")
            env = dict(os.environ, HOME=str(home),
                       CAO_X_LOCK=str(lock), CAO_X_SOCKDIR=str(sockdir),
                       CAO_X_SOCK=str(sock))
            out = subprocess.run(
                [sys.executable, str(BIN / "cao-autoreparar"),
                 "reparar", "--motivo", "teste"],
                capture_output=True, text=True, env=env, timeout=30)
            self.assertEqual(out.returncode, 0, out.stderr)
            self.assertFalse(lock.exists()); self.assertFalse(sock.exists())
            self.assertEqual(json.loads(notif.read_text()), [])
            self.assertTrue(list(notif.parent.glob("notifications.json.corrompido-*")))
            resumo = json.loads((home / ".local/share/cao/autoreparacao.json").read_text())
            self.assertFalse(resumo["mostrado"])
            self.assertTrue(any("lock" in x for x in resumo["reparacoes"]))
            out = subprocess.run([sys.executable, str(BIN / "cao-autoreparar"), "resumo"],
                                 capture_output=True, text=True, env=env, timeout=30)
            self.assertIn("Reparei", out.stdout)

    def test_shell_e_antivirus(self):
        shell = (BIN / "cao-shell").read_text()
        self.assertIn("_boot_repair_summary", shell)
        self.assertIn("Arranque auto-reparado", shell)
        self.assertIn("toast_w - 28", shell)
        self.assertIn("notif_w - 64", shell)
        self.assertIn("largura - 48", shell)
        self.assertIn("botoes2", shell)
        desktop = (BIN / "cao-desktop").read_text()
        self.assertIn("cao-autoreparar reparar", desktop)
        self.assertIn('ORDEM="normal seguro normal seguro"', desktop)
        av = subprocess.run([sys.executable, str(BIN / "cao-antivirus"), "estado"],
                            capture_output=True, text=True, timeout=60)
        self.assertIn("Firewall ufw:", av.stdout)
        upd = (BIN / "cao-update").read_text()
        self.assertIn('"ufw", "clamav"', upd)
        v = json.loads((R / "os-image/VERSION.json").read_text())
        self.assertEqual((v["version"], v["build"]), ("27.12.37", 106))

if __name__ == "__main__":
    unittest.main()
