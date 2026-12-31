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
# cao-flush: sem FLUSH nada; cloud verificado antes; so dados/ apaga
with tempfile.TemporaryDirectory() as d:
    base = Path(d); (base/"dados"/"sub").mkdir(parents=True)
    (base/"dados"/"cofre.json").write_text("COFRE")
    (base/"dados"/"sub"/"x.txt").write_text("x")
    (base/"NAO-APAGAR.txt").write_text("fica")
    (base/"cao_terminal.py").write_text("fica")
    store = {}
    def fake_cloud(method, url, body=None, token=None):
        assert token == "tok"
        doc = url.rsplit("/", 1)[1]
        if method == "PATCH":
            store[doc] = body; return 200, {}
        if method == "GET":
            return (200, store[doc]) if doc in store else (404, {})
        return 404, {}
    tf = ct.Terminal(http=fake_cloud, sleep=lambda s: None, now=lambda: 2000)
    tf.session = {"token": "tok", "uid": "uid1", "refresh": "", "email": "a@b.c"}
    # confirmacao errada: nada enviado, nada apagado
    assert ct.cao_flush(tf, base=base, confirmar=lambda: "flush",
                        cloud=True, pin="274915") is False
    assert not store and (base/"dados"/"cofre.json").exists()
    # cloud + FLUSH: upload pc-meta/pc-data, verifica, apaga so dados/
    assert ct.cao_flush(tf, base=base, confirmar=lambda: "FLUSH",
                        cloud=True, pin="274915") is True
    assert any(k.startswith("pc-meta-flush-") for k in store)
    assert any(k.startswith("pc-data-flush-") for k in store)
    meta = [v for k, v in store.items() if k.startswith("pc-meta-")][0]["fields"]
    assert meta["folder"]["stringValue"] == "terminal-usb"
    assert meta["name"]["stringValue"].endswith(".caenc")
    import base64 as _b64
    blob = b"".join(_b64.b64decode(v["fields"]["data"]["stringValue"])
                    for k, v in sorted(store.items()) if k.startswith("pc-data-"))
    assert b"COFRE" not in blob  # backup cifrado, nada em claro
    assert list((base/"dados").iterdir()) == []
    assert (base/"NAO-APAGAR.txt").read_text() == "fica"
    assert (base/"cao_terminal.py").read_text() == "fica"
    assert tf.session is None
    audit = (base/".cao-flush-audit.log").read_text()
    assert '"cloud": true' in audit and "COFRE" not in audit
    # sem-cloud + FLUSH apaga; sem sessao cloud recusa e nao apaga
    (base/"dados"/"y.txt").write_text("y")
    try:
        ct.cao_flush(tf, base=base, confirmar=lambda: "FLUSH",
                     cloud=True, pin="274915")
        raise AssertionError("cloud sem sessao passou")
    except ValueError: pass
    assert (base/"dados"/"y.txt").exists()
    assert ct.cao_flush(tf, base=base, confirmar=lambda: "FLUSH",
                        cloud=False) is True
    assert list((base/"dados").iterdir()) == []
    assert (base/"NAO-APAGAR.txt").exists()
print("test_terminal OK")

# sessao cloud auto-sync: 2 pens, fechar apaga, abrir restaura,
# lock so-leitura, offline nao apaga, conflito recusado
with tempfile.TemporaryDirectory() as d:
    penA, penB = Path(d)/"penA", Path(d)/"penB"
    for pen in (penA, penB): (pen/"dados").mkdir(parents=True)
    (penA/"dados"/"cofre.json").write_text("COFRE-A")
    (penA/"dados"/"nota.txt").write_text("ola cloud")
    store2 = {}; offline = {"on": False}
    def fake2(method, url, body=None, token=None):
        if offline["on"]: raise OSError("sem rede")
        assert token == "tok"
        doc = url.rsplit("/", 1)[1]
        if method == "PATCH": store2[doc] = body; return 200, {}
        if method == "GET":
            return (200, store2[doc]) if doc in store2 else (404, {})
        return 404, {}
    def mkterm():
        x = ct.Terminal(http=fake2, sleep=lambda s: None, now=lambda: 5000)
        x.session = {"token": "tok", "uid": "uid1", "refresh": "", "email": "a@b.c"}
        return x
    ta = mkterm(); assert ta.cloud_open("274915", base=penA)
    assert any(k == "pc-meta-terminal-session" for k in store2)
    blob = b"".join(_b64.b64decode(v["fields"]["data"]["stringValue"])
                    for k, v in sorted(store2.items())
                    if k.startswith("pc-data-terminal-session-"))
    assert b"COFRE-A" not in blob and b"ola cloud" not in blob  # cifrado
    # outra pen com sessao aberta: so-leitura, nao apaga nem sincroniza
    tb = mkterm(); assert tb.cloud_open("274915", base=penB) is False
    assert tb.cloud["read_only"] and tb.cloud_close(base=penB)
    # fechar A: sync verificado -> dados locais apagados, unlock
    (penA/"dados"/"nota.txt").write_text("editado")
    assert ta.cloud_close(base=penA)
    assert list((penA/"dados").iterdir()) == []
    # abrir B: restaura o editado
    tb2 = mkterm(); assert tb2.cloud_open("274915", base=penB)
    assert (penB/"dados"/"nota.txt").read_text() == "editado"
    assert (penB/"dados"/"cofre.json").read_text() == "COFRE-A"
    # offline ao fechar: NAO apaga, marcador pendente
    (penB/"dados"/"nota.txt").write_text("offline-edit")
    offline["on"] = True
    assert tb2.cloud_close(base=penB) is False
    assert (penB/"dados"/"nota.txt").read_text() == "offline-edit"
    assert (penB/".cao-sync-pendente.json").exists()
    # volta rede: pendente envia primeiro, depois fechar apaga
    offline["on"] = False
    tb3 = mkterm(); assert tb3.cloud_open("274915", base=penB)
    assert not (penB/".cao-sync-pendente.json").exists()
    assert tb3.cloud_close(base=penB)
    assert list((penB/"dados").iterdir()) == []
    # conflito: A restaura, B forca e sincroniza, A tenta fechar
    ta2 = mkterm(); assert ta2.cloud_open("274915", base=penA)
    tb4 = mkterm(); assert tb4.cloud_open("274915", base=penB, force=True)
    (penB/"dados"/"nota.txt").write_text("versao B")
    assert tb4.cloud_close(base=penB)
    (penA/"dados"/"nota.txt").write_text("versao A")
    assert ta2.cloud_close(base=penA) is False  # conflito: nao apaga
    assert (penA/"dados"/"nota.txt").read_text() == "versao A"
    # PIN errado nao restaura nem toca local
    # conflito pendente nao sobrescreve a versao B
    ta3 = mkterm(); assert ta3.cloud_open("274915", base=penA) is False
    assert (penA/"dados"/"nota.txt").read_text() == "versao A"
    (penA/".cao-sync-pendente.json").unlink()
    tc = mkterm()
    try:
        tc.cloud_open("000000", base=penA, force=True)
        raise AssertionError("PIN cloud errado passou")
    except ValueError: pass
    assert (penA/"dados"/"nota.txt").read_text() == "versao A"
print("test cloud-session OK")

# cao-remover: REMOVER obrigatorio, so ficheiros conhecidos,
# outros ficheiros da pen ficam, backup cloud verificado antes
with tempfile.TemporaryDirectory() as d:
    pen = Path(d) / "C_A-Terminal-USB"
    (pen / "dados").mkdir(parents=True)
    (pen / "dados" / "cofre.json").write_text("COFRE")
    for nome in ct.TERMINAL_FILES:
        if nome.startswith("."): continue
        (pen / nome).write_text("terminal:" + nome)
    (pen / ".cao-device-id").write_text("pen-x")
    (pen / "foto-familia.jpg").write_text("FICA")
    (pen / "trabalho").mkdir(); (pen / "trabalho" / "doc.txt").write_text("FICA")
    store3 = {}
    def fake3(method, url, body=None, token=None):
        doc = url.rsplit("/", 1)[1]
        if method == "PATCH": store3[doc] = body; return 200, {}
        if method == "GET":
            return (200, store3[doc]) if doc in store3 else (404, {})
        return 404, {}
    tr = ct.Terminal(http=fake3, sleep=lambda s: None, now=lambda: 9000)
    tr.session = {"token": "tok", "uid": "uid1", "refresh": "", "email": "a@b.c"}
    # sem REMOVER exato: nada enviado, nada apagado
    assert ct.cao_remover(tr, base=pen, confirmar=lambda: "remover",
                          cloud=True, pin="274915") is False
    assert not store3 and (pen / "cao_terminal.py").exists()
    # cloud + REMOVER: backup verificado, terminal fora, resto fica
    assert ct.cao_remover(tr, base=pen, confirmar=lambda: "REMOVER",
                          cloud=True, pin="274915") is True
    assert any(k.startswith("pc-meta-flush-") for k in store3)
    for nome in ct.TERMINAL_FILES + ct.TERMINAL_DIRS:
        assert not (pen / nome).exists(), nome
    assert (pen / "foto-familia.jpg").read_text() == "FICA"
    assert (pen / "trabalho" / "doc.txt").read_text() == "FICA"
    assert tr.session is None
    # pasta sem marcadores do terminal: recusado, nada apagado
    outra = Path(d) / "outra"; outra.mkdir()
    (outra / "importante.txt").write_text("FICA")
    try:
        ct.cao_remover(tr, base=outra, confirmar=lambda: "REMOVER", cloud=False)
        raise AssertionError("pasta estranha passou")
    except ValueError: pass
    assert (outra / "importante.txt").exists()
print("test cao-remover OK")
