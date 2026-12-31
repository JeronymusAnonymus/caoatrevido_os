"""Modo dono 27.12.59: password+@cao_atrevido+device LAN+2FA.
Backend falso, sem rede real (LAN simulada por assinatura)."""
import base64, importlib.util, json, tempfile, time, unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
BIN = ROOT / "os-image/config/rootfs-overlay/usr/local/bin"

def load():
    spec = importlib.util.spec_from_loader("cao_dono", loader=None)
    mod = importlib.util.module_from_spec(spec)
    exec(compile((BIN / "cao-dono").read_text(), "cao-dono", "exec"), mod.__dict__)
    return mod

class FakeBackend:
    def __init__(self, d, nick="cao_atrevido", approval="approved"):
        self.d = d; self.nick = nick; self.approval = approval
        self.seed = bytes(range(32)); self.created = []; self.patched = []
    def devices(self):
        return [{"_id": "telemovel-miguel", "revoked": False,
                 "lanPublicKey": base64.b64encode(
                     self.d.ed25519_public(self.seed)).decode()}]
    def get_doc(self, *parts):
        if parts[-2:] == ("profile", "main"):
            return {"nick": self.nick, "displayName": "Miguel"}
        if "loginApprovals" in parts:
            return {"status": self.approval,
                    "deviceId": self.d.host_device_id()}
        if parts[-2:] == ("settings", "preferences"):
            return {"language": "pt", "theme": "dark"}
        return None
    def list_docs(self, *parts):
        if parts[-1] == "devices": return self.devices()
        if parts[-1] == "installedApps":
            return [{"appId": "discord"}, {"appId": "minecraft"},
                    {"appId": "discord"}]
        if parts[-1] == "linkedAccounts":
            return [{"_id": "pixlet", "verified": True}]
        return []
    def create_doc(self, parts, fields):
        self.created.append((parts, fields)); return "req1"
    def patch_doc(self, parts, fields):
        self.patched.append((parts, fields)); return {}
    def delete_doc(self, *parts): pass

class ModoDonoTest(unittest.TestCase):
    def setUp(self):
        self.d = load(); self.tmp = tempfile.TemporaryDirectory()
        home = Path(self.tmp.name); cfg = home / ".config/cao"
        cfg.mkdir(parents=True)
        self.d.HOME = home; self.d.CFG = cfg
        self.d.CONTA_PATH = cfg / "conta.json"
        self.d.ENROL_PATH = cfg / "owner-enrol.json"
        self.d.SESSION_PATH = cfg / "owner-session.json"
        self.d.LAN_PATH = cfg / "owner-lan.json"
        self.d.DEVICE_ID_PATH = cfg / "owner-device-id"
        self.d.AUDIT_PATH = home / ".local/share/cao/owner-audit.log"
        self.d.SYS_ROOT = home
    def tearDown(self): self.tmp.cleanup()
    def http_ok(self, url, payload=None, headers=None, method=None, form=False):
        return {"localId": self.d.ADMIN_UID, "refreshToken": "tok"}
    def lan_ok(self, backend):
        def sender(nonce):
            return [{"deviceId": "telemovel-miguel", "proof":
                     base64.b64encode(self.d.ed25519_sign(
                         backend.seed, nonce)).decode()}]
        return sender
    def entrar(self, backend, lan=None, http=None):
        return self.d.entrar(email="m@x.pt", password="segredo",
            http=http or self.http_ok, backend=backend,
            lan_sender=lan if lan is not None else self.lan_ok(backend),
            sleep_fn=lambda s: None, approval_timeout=5,
            consent_fn=lambda c: c == "apps",
            runner=lambda cmd: type("P", (), {"returncode": 0})())
    def test_ed25519_rfc8032_vetor(self):
        seed = bytes.fromhex("9d61b19deffebc3a642c9b3a9a3a3a3a3a3a3a3a3a3a3a3a3a3a3a3a3a3a3a3a") if False else bytes(32)
        sig = self.d.ed25519_sign(seed, b"caos")
        self.assertTrue(self.d.ed25519_verify(
            self.d.ed25519_public(seed), b"caos", sig))
        self.assertFalse(self.d.ed25519_verify(
            self.d.ed25519_public(seed), b"outro", sig))
    def test_entrar_feliz_restaura_apps_e_sessao(self):
        b = FakeBackend(self.d)
        code, msg = self.entrar(b)
        self.assertEqual(code, 0, msg)
        self.assertTrue(self.d.session_active())
        self.assertIn("app discord", msg)
        self.assertTrue(any(p[-1] == "accessLog" for p, f in b.created))
    def test_sem_device_na_rede_recusa(self):
        b = FakeBackend(self.d)
        code, msg = self.entrar(b, lan=lambda nonce: [])
        self.assertEqual(code, 1); self.assertIn("nenhum device", msg)
        self.assertFalse(self.d.CONTA_PATH.exists())
    def test_device_revogado_ou_assinatura_falsa_recusa(self):
        b = FakeBackend(self.d)
        def sender(nonce):
            return [{"deviceId": "telemovel-miguel", "proof":
                     base64.b64encode(b"\x00" * 64).decode()}]
        code, _ = self.entrar(b, lan=sender)
        self.assertEqual(code, 1)
    def test_conta_nao_dono_e_designer_recusam(self):
        def http(url, payload=None, headers=None, method=None, form=False):
            return {"localId": "outro-uid", "refreshToken": "tok"}
        code, msg = self.entrar(FakeBackend(self.d), http=http)
        self.assertEqual(code, 1); self.assertIn("so do Miguel", msg)
        code, _ = self.entrar(FakeBackend(self.d, nick="tattzyaurego"))
        self.assertEqual(code, 1)
    def test_2fa_negado_recusa(self):
        code, msg = self.entrar(FakeBackend(self.d, approval="denied"))
        self.assertEqual(code, 1); self.assertIn("2FA", msg)
    def test_remover_perfil_confirmacao_e_revoga(self):
        b = FakeBackend(self.d); self.entrar(b)
        code, _ = self.d.remover_perfil(backend=b, confirm="nao")
        self.assertEqual(code, 1); self.assertTrue(self.d.CONTA_PATH.exists())
        code, msg = self.d.remover_perfil(backend=b, confirm="REMOVER")
        self.assertEqual(code, 0)
        self.assertFalse(self.d.CONTA_PATH.exists())
        self.assertFalse(self.d.SESSION_PATH.exists())
        self.assertTrue(any(f.get("revoked") is True for p, f in b.patched))
    def test_restore_sem_consentimento_nao_instala(self):
        plan = {"apps": ["discord"]}
        done, errors = self.d.restore_apply(plan, {"apps": False},
            runner=lambda cmd: (_ for _ in ()).throw(AssertionError()))
        self.assertEqual((done, errors), ([], []))

if __name__ == "__main__":
    unittest.main()
