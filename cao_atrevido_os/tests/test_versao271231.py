import json, os, subprocess, tempfile, unittest
from pathlib import Path
R = Path(__file__).resolve().parents[2]
DESKTOP = R / "os-image/config/rootfs-overlay/usr/local/bin/cao-desktop"
XINITRC = R / "os-image/config/rootfs-overlay/home/cao/.xinitrc"


class T(unittest.TestCase):
    def test_limpeza_x_velho_no_codigo(self):
        src = DESKTOP.read_text()
        # lock/socket velhos removidos so sem Xorg vivo
        self.assertIn("limpar_x_velho", src)
        self.assertIn('pgrep -x Xorg', src)
        self.assertIn('chmod 1777 "$X_SOCKDIR"', src)
        self.assertIn(".Xauthority.velho-", src)
        # espera o X anterior morrer antes da tentativa seguinte
        self.assertIn("esperar_x_morto", src)
        # diagnostico (EE) do log do Xorg apos falha
        self.assertIn("diagnostico_x", src)
        self.assertIn(r"grep -E '\(EE\)'", src)
        # .xinitrc espera o X aceitar ligacoes
        self.assertIn("xset q", XINITRC.read_text())

    def test_simulacao_lock_velho_arranca(self):
        # Regressao 25 dez: lock/socket de sessao X morta faziam o
        # arranque falhar com "nao consegue ligar ao servidor X".
        with tempfile.TemporaryDirectory() as td:
            t = Path(td)
            (t / "home").mkdir(); (t / "bin").mkdir(); (t / "sockdir").mkdir()
            (t / ".X0-lock").write_text("999999\n")
            (t / "sockdir/X0").touch()
            startx = t / "bin/startx"
            startx.write_text(
                "#!/bin/sh\n"
                f"printf '%s\\n' \"$$\" > '{t}/.X0-lock'\n"
                f"touch '{t}/grafico-ok'\n"
                "exit 0\n")
            startx.chmod(0o755)
            rec = t / "bin/cao-recuperar"
            rec.write_text("#!/bin/sh\nexit 0\n"); rec.chmod(0o755)
            env = dict(os.environ, HOME=str(t / "home"),
                       PATH=f"{t}/bin:/usr/bin:/bin",
                       CAO_BOOT_LOG=str(t / "boot.log"),
                       CAO_GRAFICO_OK=str(t / "grafico-ok"),
                       CAO_X_LOCK=str(t / ".X0-lock"),
                       CAO_X_SOCKDIR=str(t / "sockdir"),
                       CAO_X_SOCK=str(t / "sockdir/X0"),
                       CAO_XINITRC=str(t / "home/.xinitrc"),
                       CAO_WATCHDOG_SEG="2", CAO_PLY_WATCHDOG_SEG="2",
                       CAO_SEM_MENU_CRASH="1")
            env.pop("DISPLAY", None)
            proc = subprocess.run(["sh", str(DESKTOP)], env=env,
                                  capture_output=True, text=True, timeout=30)
            self.assertEqual(proc.returncode, 0, proc.stderr)
            log = (t / "boot.log").read_text()
            self.assertIn("lock velho do X removido", log)
            self.assertIn("socket velho do X removido", log)
            self.assertEqual(oct((t / "sockdir").stat().st_mode)[-4:], "1777")

    def test_versao_documentada(self):
        v = json.loads((R / "os-image/VERSION.json").read_text())
        self.assertEqual((v["version"], v["build"]), ("27.12.31", 100))
        for rel in ("site/updates.json", "site/atualizacoes.html",
                    "site/descarregar.html",
                    "os-image/config/rootfs-overlay/usr/share/cao/atualizacoes.html"):
            self.assertIn("27.12.31", (R / rel).read_text(), rel)


if __name__ == "__main__":
    unittest.main()
