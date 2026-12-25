import json, os, subprocess, tempfile, unittest
from pathlib import Path
R = Path(__file__).resolve().parents[2]
OV = R / "os-image/config/rootfs-overlay"

class T(unittest.TestCase):
    def test_plymouth_so_fecha_com_sudo(self):
        desk = (OV / "usr/local/bin/cao-desktop").read_text()
        # causa raiz: socket Plymouth so root; ping/quit como
        # user falham em silencio e o X batia no DRM ocupado
        self.assertIn("sudo -n plymouth quit", desk)
        self.assertIn("pgrep -x plymouthd", desk)
        self.assertNotIn("plymouth --ping", desk)
        self.assertIn("sudo -n chvt 1", desk)
        bp = (OV / "home/cao/.bash_profile").read_text()
        self.assertIn("sudo -n plymouth quit", bp)
        shell = (OV / "usr/local/bin/cao-shell").read_text()
        self.assertIn('"sudo", "-n", "plymouth", "quit"', shell)
        upd = (OV / "usr/local/bin/cao-update").read_text()
        self.assertIn("etc/sudoers.d/cao", upd)
        self.assertIn("0o440", upd)

    def test_simulacao_boot_com_plymouth_root(self):
        # Plymouth falso: ping/quit como user falham (root-only);
        # so fecha via sudo. startx falha se Plymouth vivo.
        with tempfile.TemporaryDirectory() as td:
            t = Path(td); bin_ = t / "bin"; bin_.mkdir()
            state = t / "plymouth-vivo"; state.touch()
            def fake(name, body):
                p = bin_ / name; p.write_text("#!/bin/sh\n" + body)
                p.chmod(0o755)
            fake("plymouth", f'if [ "$PLY_SUDO" = 1 ] && [ "$1" = quit ]; then rm -f "{state}"; exit 0; fi\nexit 1\n')
            fake("sudo", 'while [ "$1" = -n ]; do shift; done\nPLY_SUDO=1 exec "$@"\n')
            fake("pgrep", f'case "$*" in *plymouthd*) [ -e "{state}" ];; *) exit 1;; esac\n')
            fake("startx", f'[ -e "{state}" ] && exit 1\ntouch "$CAO_GRAFICO_OK"\nexit 0\n')
            fake("chvt", "exit 0\n"); fake("pkill", "exit 0\n")
            fake("cao-recuperar", "exit 0\n")
            env = dict(os.environ, PATH=f"{bin_}:/usr/bin:/bin",
                       HOME=str(t), CAO_BOOT_LOG=str(t / "log"),
                       CAO_GRAFICO_OK=str(t / "ok"),
                       CAO_X_LOCK=str(t / "lock"),
                       CAO_X_SOCKDIR=str(t / "sock"),
                       CAO_XINITRC=str(t / "xinitrc"),
                       CAO_WATCHDOG_SEG="2", CAO_PLY_WATCHDOG_SEG="2")
            with open(t / "out", "wb") as out:
                proc = subprocess.run(
                    ["sh", str(OV / "usr/local/bin/cao-desktop")],
                    env=env, stdout=out, stderr=out, timeout=60)
            self.assertEqual(proc.returncode, 0)
            self.assertFalse(state.exists())
            self.assertIn("Plymouth fechado (sudo",
                          (t / "log").read_text())

    def test_versao_documentada(self):
        v = json.loads((R / "os-image/VERSION.json").read_text())
        self.assertGreaterEqual(v["build"], 109)
        for rel in ("site/updates.json", "site/atualizacoes.html",
                    "os-image/config/rootfs-overlay/usr/share/cao/atualizacoes.html",
                    "site/descarregar.html"):
            self.assertIn("27.12.40", (R / rel).read_text(), rel)
