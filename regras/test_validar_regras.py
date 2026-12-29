"""Batch E: regras Firebase — fonte de verdade + validador + manifest.
Correr: python3 -m unittest regras.test_validar_regras (na raiz do repo)
ou python3 regras/test_validar_regras.py"""
import hashlib
import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import validar_regras as vr

ROOT = Path(__file__).resolve().parent.parent


class TestRegrasBatchE(unittest.TestCase):
    def test_firestore_valida(self):
        # 1435 publicadas 29 dez; repo pode estar a frente (1472
        # Batch C profileLinks, por colar) — nunca atras.
        text = vr.FIRESTORE.read_text(encoding="utf-8")
        self.assertGreaterEqual(text.count("\n"), 1435)
        self.assertEqual(vr.validate_firestore(text), [])

    def test_rtdb_265_valida(self):
        text = vr.RTDB.read_text(encoding="utf-8")
        self.assertEqual(text.count("\n"), 265)
        self.assertEqual(vr.validate_rtdb(text), [])

    def test_manifest_regista_publicado(self):
        manifest = json.loads(vr.MANIFEST.read_text(encoding="utf-8"))
        fs = manifest["published"]["firestore"]
        self.assertEqual(fs["lines"], 1435)
        self.assertEqual(
            fs["sha256"],
            "53a56c6b0e631e9119cb528e78dff74f9ed4a32a4aa42c111768b93d1ae0519c")
        rtdb = manifest["published"]["rtdb"]
        text = vr.RTDB.read_text(encoding="utf-8")
        self.assertEqual(rtdb["lines"], text.count("\n"))
        self.assertEqual(
            rtdb["sha256"],
            hashlib.sha256(text.encode("utf-8")).hexdigest())

    def test_if_dentro_de_function_e_erro(self):
        bad = ("rules_version = '2';\nservice cloud.firestore {\n"
               "  function f() { if (true) { return 1; } return 2; }\n"
               "  match /museMessages/{messageId} {\n"
               "    allow read: if isOwner(userId) && isAdmin();\n  }\n"
               "  function adminUid() { return 'x'; }\n"
               "  match /pixgramPosts/{id} { allow get: if true; }\n}\n")
        errors = vr.validate_firestore(bad)
        self.assertTrue(any("usa if" in e for e in errors), errors)

    def test_let_e_valido_var_nao(self):
        ok = ("rules_version = '2';\nservice cloud.firestore {\n"
              "  function adminUid() { let x = 'a'; return x; }\n"
              "  match /museMessages/{messageId} {\n"
              "    allow read: if isOwner(userId) && isAdmin();\n  }\n"
              "  match /pixgramPosts/{id} { allow get: if true; }\n}\n")
        self.assertEqual(vr.validate_firestore(ok), [])

    def test_escrita_aberta_e_erro(self):
        bad = ("rules_version = '2';\nservice cloud.firestore {\n"
               "  function adminUid() { return 'x'; }\n"
               "  match /museMessages/{messageId} {\n"
               "    allow read: if isOwner(userId) && isAdmin();\n  }\n"
               "  match /pixgramPosts/{id} { allow write: if true; }\n}\n")
        errors = vr.validate_firestore(bad)
        self.assertTrue(any("escrita aberta" in e for e in errors), errors)

    def test_rtdb_raiz_aberta_e_erro(self):
        errors = vr.validate_rtdb('{"rules": {".read": true}}')
        self.assertTrue(any("raiz aberta" in e for e in errors), errors)

    def test_painel_admin_tem_regras(self):
        html = (ROOT / "site" / "admin.html").read_text(encoding="utf-8")
        js = (ROOT / "site" / "admin-panel.js").read_text(encoding="utf-8")
        for needle in ("admin-regras-info", "admin-regras-partes",
                       "admin-regras-comparar", "console.firebase.google.com"):
            self.assertIn(needle, html)
        for needle in ("regras-manifest.json", "sha256Hex",
                       "renderParts", "firebase-rules-workflow.txt"):
            self.assertIn(needle, js)
        # gate admin continua
        self.assertIn("user.uid === ADMIN_UID", js)

    def test_sem_credenciais_no_workflow_txt(self):
        txt = (ROOT / "site" / "firebase-rules-workflow.txt").read_text(
            encoding="utf-8")
        self.assertIn("FIREBASE_SERVICE_ACCOUNT", txt)
        self.assertIn("secrets.FIREBASE_SERVICE_ACCOUNT", txt)
        self.assertNotIn('"private_key"', txt)
        self.assertNotIn("BEGIN PRIVATE KEY", txt)


if __name__ == "__main__":
    unittest.main()
