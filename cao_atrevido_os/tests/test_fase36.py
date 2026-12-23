import os, pathlib, subprocess, tempfile, unittest
BIN = pathlib.Path(__file__).resolve().parents[2] / "os-image/config/rootfs-overlay/usr/local/bin"
ROOT = pathlib.Path(__file__).resolve().parents[2]

class Fase36(unittest.TestCase):
    def run_cli(self, args, env_extra=None):
        env = dict(os.environ, **(env_extra or {}))
        return subprocess.run(["python3", str(BIN / "cao-seguranca")] + args,
                              capture_output=True, text=True, env=env)
    def test_sandbox_seco_sem_rede(self):
        r = self.run_cli(["sandbox", "--seco", "--", "echo", "ola"])
        self.assertEqual(r.returncode, 0)
        self.assertIn("bwrap", r.stdout)
        self.assertIn("--unshare-all", r.stdout)
        self.assertNotIn("--share-net", r.stdout)
        r = self.run_cli(["sandbox", "--rede", "--seco", "--", "echo"])
        self.assertIn("--share-net", r.stdout)
    def test_manifesto_boot_deteta_alteracao(self):
        with tempfile.TemporaryDirectory() as td:
            td = pathlib.Path(td); boot = td / "boot"; boot.mkdir()
            (boot / "vmlinuz").write_bytes(b"kernel-v1")
            env = {"CAO_SEGURANCA_BOOT": str(boot),
                   "CAO_SEGURANCA_ESTADO": str(td / "estado")}
            self.assertEqual(self.run_cli(["arranque", "guardar"], env).returncode, 0)
            self.assertEqual(self.run_cli(["arranque", "verificar"], env).returncode, 0)
            (boot / "vmlinuz").write_bytes(b"kernel-ADULTERADO")
            r = self.run_cli(["arranque", "verificar"], env)
            self.assertEqual(r.returncode, 1)
            self.assertIn("ALTERADO", r.stdout)
    def test_fechar_com_ufw_falso_e_marcador(self):
        with tempfile.TemporaryDirectory() as td:
            td = pathlib.Path(td); bindir = td / "bin"; bindir.mkdir()
            log = td / "ufw.log"
            fake = bindir / "ufw"
            fake.write_text(f"#!/bin/sh\necho \"$@\" >> {log}\nexit 0\n")
            fake.chmod(0o755)
            env = {"PATH": f"{bindir}:{os.environ['PATH']}",
                   "CAO_FIREWALL_DIRETO": "1",
                   "CAO_SEGURANCA_ESTADO": str(td / "estado")}
            r = self.run_cli(["aplicar-arranque"], env)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            chamadas = log.read_text()
            self.assertIn("default deny incoming", chamadas)
            self.assertIn("default deny routed", chamadas)
            self.assertIn("--force enable", chamadas)
            # segunda vez: marcador, nao reaplica
            log.write_text("")
            r = self.run_cli(["aplicar-arranque"], env)
            self.assertIn("ja aplicada", r.stdout)
            self.assertEqual(log.read_text(), "")
    def test_shell_servico_pacotes_versao(self):
        s = (BIN / "cao-shell").read_text()
        self.assertIn("app_seguranca", s)
        svc = ROOT / "os-image/config/rootfs-overlay/etc/systemd/system/cao-seguranca.service"
        self.assertIn("aplicar-arranque", svc.read_text())
        pkgs = (ROOT / "os-image/config/packages.txt").read_text()
        for p in ("bubblewrap", "mokutil"):
            self.assertIn(p, pkgs)
        chroot = (ROOT / "os-image/config/chroot-setup.sh").read_text()
        self.assertIn("cao-seguranca.service", chroot)
        import json
        v = json.loads((ROOT / "os-image/VERSION.json").read_text())
        self.assertEqual((v["version"], v["build"]), ("27.12.5", 74))
if __name__ == "__main__":
    unittest.main()
