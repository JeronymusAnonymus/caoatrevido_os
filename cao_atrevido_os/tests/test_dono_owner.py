"""Painel do Dono (cao-dono): so o Miguel, lista fechada, sem
segredos. Identidade falsa em pasta temporaria; nada de rede,
nada de Kapês real (so contagem de um dicionario de teste)."""
import importlib.util
import json
import os
import stat
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BIN = ROOT / "os-image/config/rootfs-overlay/usr/local/bin"


def load():
    spec = importlib.util.spec_from_loader("cao_dono", loader=None)
    mod = importlib.util.module_from_spec(spec)
    exec(compile((BIN / "cao-dono").read_text(), "cao-dono", "exec"),
         mod.__dict__)
    return mod


class DonoTest(unittest.TestCase):
    def setUp(self):
        self.d = load()
        self.tmp = tempfile.TemporaryDirectory()
        home = Path(self.tmp.name)
        cfg = home / ".config/cao"
        cfg.mkdir(parents=True)
        self.d.HOME = home
        self.d.CFG = cfg
        self.d.CONTA_PATH = cfg / "conta.json"
        self.d.ENROL_PATH = cfg / "owner-enrol.json"
        self.d.AUDIT_PATH = home / ".local/share/cao/owner-audit.log"
        self.d.SESSION_PATH = cfg / "owner-session.json"
        self.d.LAN_PATH = cfg / "owner-lan.json"
        self.d.DEVICE_ID_PATH = cfg / "owner-device-id"
        sysroot = home / "sysroot"
        (sysroot / "etc/sudoers.d").mkdir(parents=True)
        (sysroot / "etc/sudoers.d/cao").write_text(
            "cao ALL=(ALL) NOPASSWD: ALL\n")
        (sysroot / "etc/cao-os-release").write_text(
            "VERSION=27.12.53\nBUILD=122\n")
        auto = sysroot / "etc/systemd/system/getty@tty1.service.d"
        auto.mkdir(parents=True)
        (auto / "autologin.conf").write_text(
            "ExecStart=-/sbin/agetty --autologin cao %I\n")
        self.d.SYS_ROOT = sysroot

    def tearDown(self):
        self.tmp.cleanup()

    def ident(self, data):
        # Conta C_A ligada (cao-conta): UID + token + perfil do
        # servidor. {"nick": ...} sozinho ja nao e identidade.
        if set(data) == {"nick"} and data["nick"].strip("@").lower() \
                == "cao_atrevido":
            data = {"uid": self.d.ADMIN_UID, "refreshToken": "teste",
                    "profile": {"nick": "cao_atrevido",
                                "fetchedAt": 1}}
        self.d.CONTA_PATH.write_text(json.dumps(data))

    def test_sem_identidade_recusa_tudo(self):
        self.assertFalse(self.d.is_owner())
        self.assertEqual(self.d.main(["estado"]), 1)
        code, _ = self.d.acao("parar-remoto")
        self.assertEqual(code, 1)
        code, _ = self.d.registar()
        self.assertEqual(code, 1)

    def test_identity_editavel_sozinho_recusa(self):
        self.ident({"nick": "cao_atrevido", "uid": self.d.ADMIN_UID})
        self.assertFalse(self.d.is_owner())
        self.ident({"uid": "outro", "refreshToken": "teste",
                    "profile": {"nick": "tattzyaurego",
                                "role": "designer-advisor",
                                "fetchedAt": 1}})
        self.assertFalse(self.d.is_owner())

    def test_outro_nick_recusa(self):
        self.ident({"nick": "outra_pessoa"})
        self.assertFalse(self.d.is_owner())
        self.assertEqual(self.d.main(["estado"]), 1)

    def test_dono_estado_com_avisos_e_sem_segredos(self):
        self.ident({"nick": "@Cao_Atrevido"})
        # Dicionario de TESTE: o estado so pode contar, nunca mostrar.
        (self.d.CFG / "kapes.json").write_text(json.dumps(
            {"palavra-teste": "codigo-teste"}))
        st = self.d.estado()
        self.assertEqual(st["versao"], "27.12.53")
        self.assertTrue(st["sudo_sem_password"])
        self.assertTrue(st["autologin"])
        self.assertEqual(st["kapes_entradas"], 1)
        texto = self.d.estado_texto(st)
        self.assertNotIn("palavra-teste", texto)
        self.assertNotIn("codigo-teste", texto)
        self.assertNotIn(self.d.ADMIN_UID, texto)
        self.assertTrue(any("sudo SEM password" in a
                            for a in st["avisos"]))

    def test_acao_exige_registo_e_conta_certa(self):
        self.ident({"nick": "cao_atrevido"})
        chamadas = []

        class P:
            returncode = 0
            stdout = "feito"
            stderr = ""

        def runner(cmd):
            chamadas.append(cmd)
            return P()

        code, _ = self.d.acao("parar-remoto", runner=runner,
                              user="cao")
        self.assertEqual(code, 1)  # ainda nao registado
        self.assertEqual(chamadas, [])
        code, _ = self.d.registar(user="cao")
        self.assertEqual(code, 0)
        import time as _t
        self.d.SESSION_PATH.write_text(json.dumps(
            {"uid": self.d.ADMIN_UID,
             "expiresAt": int(_t.time()) + 600}))
        modo = stat.S_IMODE(os.stat(self.d.ENROL_PATH).st_mode)
        self.assertEqual(modo, 0o600)
        # Outra conta Linux com a identidade copiada: recusado.
        code, _ = self.d.acao("parar-remoto", runner=runner,
                              user="intruso")
        self.assertEqual(code, 1)
        self.assertEqual(chamadas, [])
        # Conta registada: corre o comando exato da lista fechada.
        code, out = self.d.acao("parar-remoto", runner=runner,
                                user="cao")
        self.assertEqual(code, 0)
        self.assertEqual(chamadas, [["cao-remoto", "parar"]])
        self.assertTrue(self.d.AUDIT_PATH.exists())

    def test_acao_fora_da_lista_recusada(self):
        self.ident({"nick": "cao_atrevido"})
        self.d.registar(user="cao")
        for nome in ("rm -rf /", "shell", "", "aplicar-update"):
            code, _ = self.d.acao(nome, user="cao")
            self.assertEqual(code, 2, nome)

    def test_shell_so_mostra_dono_ao_admin(self):
        shell = (BIN / "cao-shell").read_text()
        self.assertIn('("dono", "♛", "Painel do Dono")', shell)
        self.assertIn('if app_id == "dono" and not is_admin():', shell)
        self.assertIn("Shell.app_dono = app_dono", shell)
        # Instalacao generica continua a saudar Utilizador.
        self.assertIn('return "Cao_Atrevido" if is_admin() '
                      'else "Utilizador"', shell)


if __name__ == "__main__":
    unittest.main()
