#!/usr/bin/env python3
import sys, tempfile
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
import cao_terminal as ct

# cofre: cifra, PIN errado falha, nada em claro
with tempfile.TemporaryDirectory() as d:
    ct.VAULT = Path(d) / "cofre.json"
    ct.vault_save("274915", {"refresh": "SEGREDO-TESTE", "perfil": {"nick": "x"}})
    raw = ct.VAULT.read_text()
    assert "SEGREDO-TESTE" not in raw
    assert ct.vault_load("274915")["perfil"]["nick"] == "x"
    try:
        ct.vault_load("000000"); raise AssertionError("PIN errado passou")
    except ValueError: pass

# fake backend: login admin, aprovacao, flags
calls = []
def fake(method, url, body=None, token=None):
    calls.append((method, url))
    if "signInWithPassword" in url:
        return 200, {"idToken": "tok", "localId": ct.CFG["adminUid"], "refreshToken": "r"}
    if "ownerApprovals" in url:
        # RTDB: ID token em ?auth=, nunca Bearer (401 Unauthorized)
        assert "auth=tok" in url and token is None, url
    if method == "PUT" and "ownerApprovals/usb-" in url:
        assert body["status"] == "pending" and body["kind"] in ("login","painel_dono")
        return 200, body
    if method == "GET" and "ownerApprovals/usb-" in url:
        return 200, {"status": "decided", "decision": "approve"}
    if "systemFlags" in url and method == "GET":
        return 200, {"fields": {}}
    if "systemFlags" in url and method == "PATCH":
        assert "sites" in body["fields"] and "manutencao" in body["fields"]
        calls.append(("PATCH-FIELDS", body["fields"]))
        return 200, {}
    return 404, {}
t = ct.Terminal(http=fake, sleep=lambda s: None, now=lambda: 1000)
t.login("a@b.c", "pw"); assert t.is_admin
assert t.request_approval("login", "t", "s") is True
t.require_owner("teste")
out = t.set_flags({"emergencia": True}); assert out["emergencia"]

# nao-admin recusado antes de pedir 2FA
t.session["uid"] = "outro"
try:
    t.require_owner("x"); raise AssertionError("nao-admin passou")
except ValueError: pass
# manutencao sites proprios: EMERGENCIA + 2FA, site invalido recusado
import builtins
t.session["uid"] = ct.CFG["adminUid"]
builtins.input = lambda prompt="": "EMERGENCIA"
assert t.run("cao-dono manutencao pixlet on")
patch = [c for c in calls if c[0] == "PATCH-FIELDS"][-1][1]
assert patch["sites"]["mapValue"]["fields"]["pixlet"]["booleanValue"] is True
assert patch["sites"]["mapValue"]["fields"]["caos"]["booleanValue"] is False
n_patch = len([c for c in calls if c[0] == "PATCH-FIELDS"])
assert t.run("cao-dono manutencao google.com on")  # terceiro: recusado
assert len([c for c in calls if c[0] == "PATCH-FIELDS"]) == n_patch
builtins.input = lambda prompt="": "errado"
assert t.run("cao-dono manutencao todos on")  # sem EMERGENCIA cancela
assert len([c for c in calls if c[0] == "PATCH-FIELDS"]) == n_patch
builtins.input = lambda prompt="": "EMERGENCIA"
assert t.run("cao-dono manutencao todos on")
patch = [c for c in calls if c[0] == "PATCH-FIELDS"][-1][1]
assert patch["manutencao"]["booleanValue"] is True
assert all(v["booleanValue"] for v in patch["sites"]["mapValue"]["fields"].values())

# cao-update fake: manifesto, SHA, backup cofre, nao apaga dados, reinicia
import hashlib, json as _json
with tempfile.TemporaryDirectory() as d:
    dest = Path(d); (dest/"dados").mkdir()
    (dest/"dados"/"cofre.json").write_text("COFRE-ORIGINAL")
    (dest/"cao_terminal.py").write_text("velho")
    novos = {n: ("novo:"+n).encode() for n in ct.UPDATE_FILES}
    man = {"versao": "9.9.9", "sha256": {n: hashlib.sha256(v).hexdigest() for n,v in novos.items()}}
    def fake_fetch(url):
        if url.endswith("atualizacao.json"): return _json.dumps(man).encode()
        return novos[url.rsplit("/",1)[1]]
    reiniciou = []
    assert ct.aplicar_update(fetch=fake_fetch, destino=dest,
        reiniciar=lambda: reiniciou.append(True), confirmar=lambda v: True)
    assert reiniciou and (dest/"cao_terminal.py").read_text() == "novo:cao_terminal.py"
    assert (dest/"dados"/"cofre.json").read_text() == "COFRE-ORIGINAL"
    backups = list((dest/"dados").glob("backup-*/cofre.json")); assert backups
    # SHA errado: nada alterado
    man["sha256"]["cao_terminal.py"] = "0"*64
    try:
        ct.aplicar_update(fetch=fake_fetch, destino=dest,
            reiniciar=lambda: None, confirmar=lambda v: True)
        raise AssertionError("SHA errado passou")
    except ValueError: pass
    assert (dest/"cao_terminal.py").read_text() == "novo:cao_terminal.py"
print("test_terminal OK")
