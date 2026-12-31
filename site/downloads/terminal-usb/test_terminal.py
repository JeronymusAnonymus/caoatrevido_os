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
        assert body["fields"]["emergencia"]["booleanValue"] is True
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
print("test_terminal OK")
