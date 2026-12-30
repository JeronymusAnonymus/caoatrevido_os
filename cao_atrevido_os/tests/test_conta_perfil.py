"""Conta C_A no perfil do desktop + cargo Designer/Aconselhador
(27.12.55). Sem rede: backend falso.

Cobre: ligar conta (password nunca guardada, estado 600),
perfil/Premium/cargo vindos do servidor, regras antigas sem
roles (403 = sem cargo, perfil nao trava), offline mostra
ultimo conhecido stale, sair apaga token+cache, troca de
conta sem residuos, identity.json editavel nao e admin,
Designer nao e admin/dono, aconselhar so com cargo confirmado
no servidor, regras (roles/designFeedback so admin escreve
cargo, propostas privadas autor+admin) e helpers puros da
area de designer da app (designer.js via node).
"""
import importlib.util
import json
import os
import pathlib
import stat
import subprocess
import tempfile
import time
import unittest
from importlib.machinery import SourceFileLoader

HERE = pathlib.Path(__file__).resolve().parent
REPO = HERE.parents[1]
BIN = REPO / "os-image/config/rootfs-overlay/usr/local/bin"


def load(name, filename):
    spec = importlib.util.spec_from_loader(
        name, SourceFileLoader(name, str(BIN / filename)))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


cc = load("cao_conta", "cao-conta")
dono = load("cao_dono", "cao-dono")


class FakeBackend:
    def __init__(self, docs=None, links=None, fail_role=False,
                 offline=False):
        self.docs = docs or {}
        self.links = links or []
        self.fail_role = fail_role
        self.offline = offline
        self.created = []

    def get_doc(self, *parts):
        if self.offline:
            raise cc.OfflineError("sem rede")
        if parts[0] == "roles" and self.fail_role:
            raise cc.ContaError("Servidor respondeu 403: denied")
        return self.docs.get("/".join(parts))

    def list_docs(self, *parts):
        if self.offline:
            raise cc.OfflineError("sem rede")
        return self.links

    def create_doc(self, collection, fields):
        self.created.append((collection, fields))
        return "doc123"


def designer_state():
    return {"uid": "uid-amigo", "refreshToken": "tok",
            "profile": {"nick": "tattzyaurego", "role": "",
                        "fetchedAt": 1}}


class ContaPerfilTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = pathlib.Path(self.tmp.name) / "conta.json"
        os.environ["CAO_CONTA_STATE"] = str(self.path)

    def tearDown(self):
        os.environ.pop("CAO_CONTA_STATE", None)
        self.tmp.cleanup()

    def test_perfil_premium_cargo_do_servidor(self):
        state = designer_state()
        backend = FakeBackend(docs={
            "users/uid-amigo/profile/main": {
                "nick": "tattzyaurego", "displayName": "Amigo",
                "minecraftName": "Tattzy", "tier": "free"},
            "premium/uid-amigo": {"level": "premium", "active": True},
            "roles/uid-amigo": {"role": "designer-advisor",
                                "active": True},
        }, links=[{"verified": True}])
        profile = cc.fetch_profile(state, backend=backend, now=100)
        self.assertEqual(profile["nick"], "tattzyaurego")
        self.assertEqual(profile["tier"], "premium")
        self.assertEqual(profile["role"], "designer-advisor")
        self.assertFalse(profile["stale"])
        self.assertTrue(cc.has_designer_role(state))
        self.assertFalse(cc.is_admin_state(state))

    def test_regras_antigas_sem_roles_nao_travam_perfil(self):
        state = designer_state()
        backend = FakeBackend(docs={
            "users/uid-amigo/profile/main": {"nick": "tattzyaurego",
                                             "displayName": "Amigo"},
        }, fail_role=True)
        profile = cc.fetch_profile(state, backend=backend)
        self.assertEqual(profile["nick"], "tattzyaurego")
        self.assertEqual(profile["role"], "")

    def test_cargo_revogado_desaparece(self):
        state = designer_state()
        backend = FakeBackend(docs={
            "users/uid-amigo/profile/main": {"nick": "tattzyaurego"},
            "roles/uid-amigo": {"role": "designer-advisor",
                                "active": False},
        })
        self.assertEqual(
            cc.fetch_profile(state, backend=backend)["role"], "")

    def test_offline_mostra_ultimo_conhecido_stale(self):
        state = designer_state()
        state["profile"] = {"nick": "tattzyaurego",
                            "displayName": "Amigo", "fetchedAt": 5}
        profile = cc.sync(state, backend=FakeBackend(offline=True),
                          save_fn=lambda: None)
        self.assertTrue(profile["stale"])
        self.assertEqual(profile["nick"], "tattzyaurego")

    def test_estado_600_e_sair_apaga_tudo(self):
        state = designer_state()
        cc.save_state(state, self.path)
        mode = stat.S_IMODE(self.path.stat().st_mode)
        self.assertEqual(mode, 0o600)
        cc.clear_state(self.path)
        self.assertFalse(self.path.exists())
        self.assertEqual(cc.estado_dict(cc.load_state(self.path))
                         ["ligado"], False)

    def test_identity_editavel_nao_e_admin_nem_dono(self):
        # So nick/uid escritos a mao: sem conta ligada, nada.
        self.assertFalse(cc.is_admin_state(
            {"uid": cc.ADMIN_UID,
             "profile": {"nick": "cao_atrevido", "fetchedAt": 1}}))
        self.assertFalse(dono.is_owner(
            {"nick": "cao_atrevido", "uid": dono.ADMIN_UID}))
        # Designer com conta ligada continua sem ser admin/dono.
        state = designer_state()
        state["profile"]["role"] = "designer-advisor"
        self.assertFalse(cc.is_admin_state(state))
        self.assertFalse(dono.is_owner(state))
        # Miguel com conta ligada e perfil do servidor: admin.
        miguel = {"uid": cc.ADMIN_UID, "refreshToken": "tok",
                  "profile": {"nick": "cao_atrevido", "fetchedAt": 1}}
        self.assertTrue(cc.is_admin_state(miguel))
        self.assertTrue(dono.is_owner(miguel))

    def test_entrar_nao_guarda_password_e_troca_sem_residuos(self):
        cc.save_state(designer_state(), self.path)

        def http(url, payload=None, headers=None, method=None,
                 form=False):
            if "signInWithPassword" in url:
                return {"localId": "uid-novo", "refreshToken": "tok2"}
            if "securetoken" in url:
                return {"id_token": "id", "expires_in": 3600}
            if "/profile/main" in url:
                return {"fields": {
                    "nick": {"stringValue": "outro"},
                    "displayName": {"stringValue": "Outro"}}}
            return {}

        import io
        code = cc.cmd_entrar(
            ["entrar", "--stdin"], http=http,
            stdin=io.StringIO("amigo@example.com\nsegredo-teste\n"))
        self.assertEqual(code, 0)
        saved = self.path.read_text()
        self.assertNotIn("segredo-teste", saved)
        self.assertNotIn("tattzyaurego", saved)
        state = json.loads(saved)
        self.assertEqual(state["uid"], "uid-novo")
        self.assertEqual(state["profile"]["nick"], "outro")

    def test_aconselhar_so_com_cargo_confirmado(self):
        cc.save_state(designer_state(), self.path)
        sem_cargo = FakeBackend(docs={
            "users/uid-amigo/profile/main": {"nick": "tattzyaurego"}})
        self.assertEqual(cc.cmd_aconselhar(
            ["aconselhar", "dock", "mais", "vidro", "liquido"],
            backend=sem_cargo), 1)
        self.assertEqual(sem_cargo.created, [])
        com_cargo = FakeBackend(docs={
            "users/uid-amigo/profile/main": {"nick": "tattzyaurego"},
            "roles/uid-amigo": {"role": "designer-advisor",
                                "active": True}})
        self.assertEqual(cc.cmd_aconselhar(
            ["aconselhar", "dock", "mais", "vidro", "liquido"],
            backend=com_cargo), 0)
        collection, fields = com_cargo.created[0]
        self.assertEqual(collection, "designFeedback")
        self.assertEqual(fields["status"], "pendente")
        self.assertEqual(fields["fromUid"], "uid-amigo")

    def test_tier_igual_ao_site(self):
        self.assertEqual(cc.compute_tier(cc.ADMIN_UID, None, 0), "plus")
        self.assertEqual(cc.compute_tier("u", None, 2), "premium")
        self.assertEqual(cc.compute_tier("u", None, 1), "starter")
        self.assertEqual(cc.compute_tier("u", None, 0), "free")
        self.assertEqual(cc.compute_tier(
            "u", {"level": "plus", "active": False}, 0), "free")


class RegrasDesignerTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rules = (REPO / "site/firestore.rules").read_text()

    def test_cargo_so_admin_escreve(self):
        self.assertIn("match /roles/{userId}", self.rules)
        self.assertIn(
            "allow create, update: if isAdmin() && validRole();",
            self.rules)
        self.assertIn("data.grantedBy == adminUid()", self.rules)
        self.assertIn("data.role == 'designer-advisor'", self.rules)

    def test_propostas_privadas_autor_e_admin(self):
        self.assertIn("match /designFeedback/{proposalId}", self.rules)
        self.assertIn("hasDesignerRole()", self.rules)
        self.assertIn("request.auth.uid == resource.data.fromUid",
                      self.rules)
        self.assertIn("data.status == 'pendente'", self.rules)
        # Admin so muda estado/resposta; autor nao se aceita a si.
        self.assertIn(".hasOnly(['status', 'reply', 'updatedAt'])",
                      self.rules)


class DesignerAppTest(unittest.TestCase):
    def test_helpers_puros_designer_js(self):
        script = """
import { designerAccess, validProposal, proposalPayload }
  from "./site/app/designer.js";
const ok = (c, m) => { if (!c) { console.error(m); process.exit(1); } };
ok(!designerAccess(null, false), "sem cargo nao entra");
ok(!designerAccess({role:"designer-advisor",active:false}, false),
   "revogado nao entra");
ok(designerAccess({role:"designer-advisor",active:true}, false),
   "com cargo entra");
ok(designerAccess(null, true), "Miguel entra para rever");
ok(validProposal({title:"Dock vidro", category:"dock",
  text:"Mais Liquid Glass na dock, por favor.",
  colors:"#ff6b2c,#3478f6", link:""}), "proposta valida");
ok(!validProposal({title:"x", category:"dock",
  text:"curto", colors:"vermelho", link:"http://x"}),
   "proposta invalida recusada");
const p = proposalPayload({title:"Dock", category:"dock",
  text:"Mais vidro na dock do OS.", colors:"#ff6b2c", link:""},
  {uid:"u1"}, "tattzyaurego", () => "TS");
ok(p.status === "pendente" && p.fromUid === "u1" &&
   p.fromNick === "tattzyaurego" && p.reply === "", "payload");
console.log("designer.js ok");
"""
        proc = subprocess.run(
            ["node", "--input-type=module", "-e", script],
            cwd=REPO, capture_output=True, text=True, timeout=30)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("designer.js ok", proc.stdout)

    def test_area_escondida_sem_cargo_e_sw_novo(self):
        html = (REPO / "site/app/index.html").read_text()
        self.assertIn('id="tab-designer-button"', html)
        self.assertIn('data-tab="designer" hidden', html)
        sw = (REPO / "site/app/sw.js").read_text()
        self.assertIn("cao-app-v41", sw)
        self.assertIn("./designer.js", sw)


if __name__ == "__main__":
    unittest.main()
