"""Regras Firebase — fonte de verdade + validador + manifest + partes.
Correr: python3 -m unittest regras.test_validar_regras (na raiz do repo)
ou python3 regras/test_validar_regras.py"""
import hashlib
import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import dividir_regras as dr
import validar_regras as vr
import verificar_publicado as vp

ROOT = Path(__file__).resolve().parent.parent


class TestRegrasBatchE(unittest.TestCase):
    def test_firestore_valida(self):
        # 1435 publicadas 29 dez; repo pode estar a frente (1472
        # Batch C profileLinks, por colar) — nunca atras.
        text = vr.FIRESTORE.read_text(encoding="utf-8")
        self.assertGreaterEqual(text.count("\n"), 1435)
        self.assertEqual(vr.validate_firestore(text), [])

    def test_rtdb_271_valida(self):
        # Repo 271 (30 dez: correcao publicStats versao/mes
        # explicitos); publicado continua 265 (23 dez).
        text = vr.RTDB.read_text(encoding="utf-8")
        self.assertEqual(text.count("\n"), 271)
        self.assertEqual(vr.validate_rtdb(text), [])

    def test_manifest_regista_publicado(self):
        manifest = json.loads(vr.MANIFEST.read_text(encoding="utf-8"))
        fs = manifest["published"]["firestore"]
        self.assertEqual(fs["lines"], 1435)
        self.assertEqual(
            fs["sha256"],
            "53a56c6b0e631e9119cb528e78dff74f9ed4a32a4aa42c111768b93d1ae0519c")
        rtdb = manifest["published"]["rtdb"]
        self.assertEqual(rtdb["lines"], 265)
        self.assertEqual(
            rtdb["sha256"],
            "70361e43424caa6adf121c9dce592b6c104450ba9b4255b602d993c8904bb852")
        # seccao repo bate com os ficheiros reais
        for key, path in (("firestore", vr.FIRESTORE), ("rtdb", vr.RTDB)):
            text = path.read_text(encoding="utf-8")
            repo = manifest["repo"][key]
            self.assertEqual(repo["lines"], text.count("\n"), key)
            self.assertEqual(repo["chars"], len(text), key)
            self.assertEqual(
                repo["sha256"],
                hashlib.sha256(text.encode("utf-8")).hexdigest(), key)
            self.assertIn("console.firebase.google.com",
                          repo["consoleUrl"], key)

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
                       "renderParts", "splitParts", "9500",
                       "firebase-rules-workflow.txt"):
            self.assertIn(needle, js)
        # gate admin: visibilidade chamada no ciclo de auth
        self.assertIn("user.uid === ADMIN_UID", js)
        self.assertIn("onAuthStateChanged(auth, updatePanelVisibility)", js)
        self.assertIn("panel.hidden = !isAdmin", js)

    def test_sem_credenciais_no_workflow_txt(self):
        txt = (ROOT / "site" / "firebase-rules-workflow.txt").read_text(
            encoding="utf-8")
        self.assertIn("FIREBASE_SERVICE_ACCOUNT", txt)
        self.assertIn("secrets.FIREBASE_SERVICE_ACCOUNT", txt)
        self.assertNotIn("BEGIN PRIVATE KEY", txt)
        # v2: dry-run, aprovacao, anotacao de permissao, verificacao
        for needle in ("--dry-run", "environment: firebase-rules",
                       "::error", "verificar_publicado.py",
                       "roles/serviceusage.serviceUsageConsumer",
                       "roles/firebaserules.admin",
                       "roles/firebasedatabase.admin"):
            self.assertIn(needle, txt)


class TestArmadilhas30Dez(unittest.TestCase):
    """Known-bad: cada armadilha tem de ser apanhada."""

    def test_firestore_metodo_sdk_e_erro(self):
        bad = ("rules_version = '2';\nservice cloud.firestore {\n"
               "  function adminUid() { return 'x'; }\n"
               "  match /museMessages/{messageId} {\n"
               "    allow read: if isOwner(userId) && isAdmin() &&"
               " doc('users').exists();\n  }\n"
               "  match /pixgramPosts/{id} { allow get: if true; }\n}\n")
        errors = vr.validate_firestore(bad)
        self.assertTrue(any("doc()" in e for e in errors), errors)

    def test_firestore_match_wildcard_mal_formado(self):
        errors = vr.check_match_paths(
            "match /users/{userId=**}/posts { }")
        self.assertTrue(any("último segmento" in e for e in errors), errors)
        errors = vr.check_match_paths("match /users/x{userId} { }")
        self.assertTrue(any("segmento todo" in e for e in errors), errors)
        self.assertEqual(
            vr.check_match_paths("match /users/{userId} { }"), [])

    def test_firestore_caminho_documento_impar(self):
        errors = vr.check_document_paths(
            "exists(/databases/$(database)/documents/users)")
        self.assertTrue(any("nº par" in e for e in errors), errors)
        self.assertEqual(vr.check_document_paths(
            "exists(/databases/$(database)/documents/users/$(uid))"), [])

    def test_rtdb_matches_string_e_erro_regex_ok(self):
        bad = json.dumps({"rules": {"x": {
            ".validate": "newData.val().matches('^[a-z]+$')"}}})
        errors = vr.validate_rtdb(bad)
        self.assertTrue(any("regex" in e for e in errors), errors)
        ok = json.dumps({"rules": {
            "groups": {}, "chat": {}, "presence": {}, "reports": {},
            "hackWarnings": {}, "publicStats": {},
            "x": {".validate": "newData.val().matches(/^[a-z]+$/)"}}})
        self.assertEqual(vr.validate_rtdb(ok), [])

    def test_rtdb_numchildren_e_erro(self):
        bad = json.dumps({"rules": {"x": {
            ".validate": "newData.numChildren() < 5"}}})
        errors = vr.validate_rtdb(bad)
        self.assertTrue(any("numChildren" in e for e in errors), errors)

    def test_rtdb_other_sem_explicitos_e_erro(self):
        # O bug publicStats original: hasChildren + $other fechado
        # sem nos explicitos rejeita os campos bons.
        bad = json.dumps({"rules": {
            "groups": {}, "chat": {}, "presence": {}, "reports": {},
            "hackWarnings": {},
            "publicStats": {"pcs": {"$id": {
                ".validate": "newData.hasChildren(['versao','mes'])",
                "$other": {".validate": False}}}}}})
        errors = vr.validate_rtdb(bad)
        self.assertTrue(any("$other rejeita" in e for e in errors), errors)
        # corrigido: nos explicitos -> sem erro
        good = json.loads(bad)
        node = good["rules"]["publicStats"]["pcs"]["$id"]
        node["versao"] = {".validate": "newData.isString()"}
        node["mes"] = {".validate": "newData.isString()"}
        self.assertEqual(vr.validate_rtdb(json.dumps(good)), [])

    def test_partes_reconstroem_original(self):
        for label, path, header in dr.SOURCES:
            text = path.read_text(encoding="utf-8")
            parts = dr.split_parts(text, header, path.name)
            self.assertGreater(len(parts), 1, label)
            self.assertTrue(
                all(len(p) <= dr.MAX_CHARS + 80 for p in parts), label)
            self.assertEqual(dr.rebuild(parts), text, label)

    def test_verificar_publicado_helpers(self):
        self.assertEqual(
            vp.normalize_rtdb('{"b": 1, "a": 2}'),
            vp.normalize_rtdb('{"a":2,"b":1}'))
        msg = vp.name_missing_permission(
            "403 serviceusage.services.get denied")
        self.assertIn("serviceusage.services.get", msg)
        self.assertNotIn("token", vp.name_missing_permission("boom"))


if __name__ == "__main__":
    unittest.main()
