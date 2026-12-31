"""Comandos exclusivos cao-dono (27.12.65): fake backend."""
import importlib.util
import json
import tempfile
import time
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


class FakeBackend:
    def __init__(self):
        self.docs = {("systemFlags", "current"): {"registos": True},
                     ("nicks", "maria"): {"uid": "uid-maria"}}
        self.lists = {("users", "uid-maria", "devices"):
                      [{"_id": "d1", "revoked": False},
                       {"_id": "d2", "revoked": True}],
                      ("users", "uid-maria", "webDevices"):
                      [{"_id": "w1", "revoked": False}],
                      ("users", "uid-maria", "accessLog"):
                      [{"method": "password"}] * 3,
                      ("nicks",): [{"_id": "maria"}],
                      ("punishments",): [],
                      ("ownerPanelAudit",): []}
        self.audit = []

    def get_doc(self, *p):
        return self.docs.get(tuple(p))

    def list_docs(self, *p):
        return list(self.lists.get(tuple(p), []))

    def set_doc(self, parts, fields):
        self.docs[tuple(parts)] = fields

    def patch_doc(self, parts, fields):
        for dev in self.lists.get(tuple(parts[:-1]), []):
            if dev["_id"] == parts[-1]:
                dev.update(fields)

    def create_doc(self, parts, fields):
        self.audit.append(fields)
        return "a1"

    def token(self):
        return "fake"


class ComandosTest(unittest.TestCase):
    def setUp(self):
        self.d = load()
        self.tmp = tempfile.TemporaryDirectory()
        cfg = Path(self.tmp.name) / ".config/cao"
        cfg.mkdir(parents=True)
        self.d.CFG = cfg
        self.d.CONTA_PATH = cfg / "conta.json"
        self.d.SESSION_PATH = cfg / "owner-session.json"
        self.d.AUDIT_PATH = Path(self.tmp.name) / "audit.log"
        self.d.CONTA_PATH.write_text(json.dumps({
            "uid": self.d.ADMIN_UID, "refreshToken": "x",
            "profile": {"nick": "cao_atrevido", "fetchedAt": 1}}))
        self.d.SESSION_PATH.write_text(json.dumps({
            "uid": self.d.ADMIN_UID,
            "expiresAt": int(time.time()) + 600}))
        self.be = FakeBackend()

    def test_emergencia_flags_anuncio(self):
        self.assertEqual(self.d.cmd_emergencia("on", self.be)[0], 0)
        flags = self.be.docs[("systemFlags", "current")]
        self.assertTrue(flags["emergencia"])
        self.assertFalse(flags["registos"])
        self.assertEqual(self.d.cmd_anuncio(["ola", "mundo"], self.be)[0], 0)
        self.assertEqual(self.be.docs[("systemFlags", "current")]["aviso"],
                         "ola mundo")
        code, msg = self.d.cmd_flags([], self.be)
        self.assertEqual(code, 0)
        self.assertIn("emergencia: ATIVA", msg)
        self.assertTrue(self.be.audit)

    def test_sem_sessao_2fa_recusa(self):
        self.d.SESSION_PATH.write_text("{}")
        code, msg = self.d.cmd_stats(self.be)
        self.assertEqual(code, 1)
        self.assertIn("2FA", msg)

    def test_revogar_e_investigate(self):
        code, msg = self.d.cmd_revogar("@maria", self.be)
        self.assertEqual(code, 0)
        self.assertIn("2 device", msg)
        code, msg = self.d.cmd_investigate(
            "@maria", self.be, http=lambda *a, **k: {})
        self.assertEqual(code, 0)
        self.assertIn("Investigacao @maria", msg)
        self.assertIn("Nada foi feito", msg)

    def test_score_puro(self):
        pontos, evid = self.d.investigate_score({
            "devices": [{"revoked": True}] * 2,
            "accessLog": [{}] * 25,
            "punishment": {"type": "warn"}, "profile": None})
        self.assertGreaterEqual(pontos, 60)
        self.assertTrue(evid)


if __name__ == "__main__":
    unittest.main()
