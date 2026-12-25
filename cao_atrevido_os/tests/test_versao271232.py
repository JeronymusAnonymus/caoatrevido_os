import json, os, subprocess, tempfile, unittest
from pathlib import Path
R = Path(__file__).resolve().parents[2]
OV = R / "os-image/config/rootfs-overlay"
PROFILE = OV / "home/cao/.bash_profile"
DESKTOP = OV / "usr/local/bin/cao-desktop"
RECUPERAR = OV / "usr/local/bin/cao-recuperar"
SHELL = OV / "usr/local/bin/cao-shell"


class T(unittest.TestCase):
    def test_sem_latch_no_codigo(self):
        prof = PROFILE.read_text()
        # recuperacao ja nao salta o desktop: tenta sempre primeiro
        self.assertNotIn('if [ "$CAO_MODO" = "recuperacao" ]', prof)
        self.assertIn("CAO_SAFE_DESKTOP=1 cao-desktop", prof)
        desk = DESKTOP.read_text()
        # sucesso limpa o contador; uma so falha por arranque
        self.assertIn("cao-recuperar sucesso", desk)
        self.assertEqual(desk.count('cao-recuperar falha "grafico"'), 1)
        self.assertNotIn('falha "grafico-$MODO"', desk)
        # shell marca sucesso ao desenhar; menu opcao 1 tambem
        self.assertIn('"cao-recuperar", "sucesso"', SHELL.read_text())
        self.assertIn("if rc==0: sucesso()", RECUPERAR.read_text())

    def test_contador_preso_desbloqueia(self):
        # Regressao 25 dez: contador a 5 falhas -> arranque ia
        # sempre para recuperacao/terminal (ESC), desktop nunca
        # arrancava sozinho. Agora: inicio diz recuperacao, mas
        # o caminho do profile tenta o desktop seguro, e o
        # sucesso limpa o contador para o arranque seguinte.
        with tempfile.TemporaryDirectory() as td:
            env = dict(os.environ, CAO_STATE_DIR=td)
            for _ in range(5):
                subprocess.run(["python3", str(RECUPERAR), "falha", "grafico"],
                               env=env, capture_output=True, check=True)
            modo = subprocess.run(["python3", str(RECUPERAR), "inicio"],
                                  env=env, capture_output=True, text=True)
            self.assertEqual(modo.stdout.strip(), "recuperacao")
            # o profile, neste modo, corre CAO_SAFE_DESKTOP=1
            # cao-desktop (nao o menu) - garantido pelo teste acima;
            # aqui prova-se que o sucesso desse desktop limpa tudo:
            subprocess.run(["python3", str(RECUPERAR), "sucesso"],
                           env=env, capture_output=True, check=True)
            modo2 = subprocess.run(["python3", str(RECUPERAR), "inicio"],
                                   env=env, capture_output=True, text=True)
            self.assertEqual(modo2.stdout.strip(), "normal")
            estado = json.loads((Path(td) / "boot-state.json").read_text())
            self.assertEqual(estado["falhas"], 0)

    def test_profile_simulado_tenta_desktop_com_falhas(self):
        # Simula o bloco do .bash_profile com cao-desktop falso:
        # mesmo em modo recuperacao, o desktop e tentado e o
        # menu nao abre quando ele tem sucesso.
        with tempfile.TemporaryDirectory() as td:
            t = Path(td); (t / "bin").mkdir()
            for nome, corpo in (
                ("cao-recuperar", "echo recuperacao\n"),
                ("cao-desktop", f"echo tentou >> {t}/tentou\nexit 0\n"),
                ("plymouth", "exit 0\n"), ("chvt", "exit 0\n"),
                ("cao", f"echo menu-ou-terminal >> {t}/tentou\nexit 0\n"),
            ):
                f = t / "bin" / nome
                f.write_text("#!/bin/sh\n" + corpo); f.chmod(0o755)
            bloco = PROFILE.read_text()
            ini = bloco.index("CAO_MODO=")
            fim = bloco.index("fi\n", bloco.index("cao-recuperar menu || cao", ini)) + 3
            script = bloco[ini:fim]
            env = dict(os.environ, PATH=f"{t}/bin:/usr/bin:/bin")
            proc = subprocess.run(["sh", "-c", script], env=env,
                                  capture_output=True, text=True, timeout=20)
            self.assertEqual(proc.returncode, 0, proc.stderr)
            self.assertEqual((t / "tentou").read_text().strip(), "tentou")

    def test_versao_documentada(self):
        v = json.loads((R / "os-image/VERSION.json").read_text())
        self.assertEqual((v["version"], v["build"]), ("27.12.32", 101))
        for rel in ("site/updates.json", "site/atualizacoes.html",
                    "site/descarregar.html",
                    "os-image/config/rootfs-overlay/usr/share/cao/atualizacoes.html"):
            self.assertIn("27.12.32", (R / rel).read_text(), rel)


if __name__ == "__main__":
    unittest.main()
