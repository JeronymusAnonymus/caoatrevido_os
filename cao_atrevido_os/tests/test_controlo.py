"""Testes do cao-controlo integrado (27.12.54).

Corre com: python3 tests/test_controlo.py
Sem rede: backend e HTTP falsos. Cobre a allowlist original
(10 casos) + timestamp real da app (createdAt serverTimestamp),
confirmacao contra o nome real, poll_once (executa uma vez,
expira, recusa shell, ignora outro PC, revogado/removido para,
ack antes de destrutivo), payloads Firestore (updateMask, nunca
revoked/trusted) e sign_in/entrar sem guardar palavra-passe.
"""
import importlib.util
import json
import os
import pathlib
import stat
import tempfile
import time
from importlib.machinery import SourceFileLoader

HERE = pathlib.Path(__file__).resolve().parent
TARGET = (HERE.parents[1] / "os-image/config/rootfs-overlay"
          "/usr/local/bin/cao-controlo")
spec = importlib.util.spec_from_loader(
    "cc", SourceFileLoader("cc", str(TARGET)))
cc = importlib.util.module_from_spec(spec)
spec.loader.exec_module(cc)

passed = 0


def check(cond, label):
    global passed
    assert cond, label
    passed += 1
    print("ok -", label)


now = time.time()
base = {"status": "pending", "targetDeviceId": "dev1",
        "type": "ping", "createdAtEpoch": now}

# --- os 10 casos originais ---
check(cc.command_is_valid(base, "dev1", now)[0], "ping valido")
check(not cc.command_is_valid({**base, "type": "shell"},
                              "dev1", now)[0], "nunca shell livre")
check(not cc.command_is_valid({**base, "type": "rm -rf"},
                              "dev1", now)[0], "tipo inventado recusado")
check(not cc.command_is_valid(base, "outro", now)[0], "outro PC")
check(not cc.command_is_valid({**base, "createdAtEpoch": now - 9999},
                              "dev1", now)[0], "expirado (epoch)")
check(not cc.command_is_valid({**base, "status": "done"},
                              "dev1", now)[0], "repetido")
check(not cc.command_is_valid({**base, "type": "shutdown"},
                              "dev1", now)[0], "sem confirmacao")
check(cc.command_is_valid(
    {**base, "type": "shutdown", "confirm": "PC do Miguel",
     "deviceName": "PC do Miguel"}, "dev1", now)[0],
    "confirmacao certa")
check(not cc.command_is_valid({**base, "type": "message",
                               "text": ""}, "dev1", now)[0],
      "mensagem vazia")
check(cc.command_is_valid({**base, "type": "message",
                           "text": "ola"}, "dev1", now)[0],
      "mensagem valida")

# --- createdAt real da app: serverTimestamp -> timestampValue ---
iso = cc.rfc3339(now - 30)
real = {"status": "pending", "targetDeviceId": "dev1",
        "type": "status", "createdAt": iso}
check(cc.command_is_valid(real, "dev1", now)[0],
      "createdAt ISO (app real) aceite")
check(cc.command_is_valid({**real, "createdAt": cc.rfc3339(now - 601)},
                          "dev1", now) == (False, "expirado"),
      "createdAt ISO expirado aos 10 min")
check(not cc.command_is_valid({k: v for k, v in real.items()
                               if k != "createdAt"}, "dev1", now)[0],
      "sem data recusado")
check(not cc.command_is_valid(
    {**real, "createdAt": cc.rfc3339(now + 3600)}, "dev1", now)[0],
    "data no futuro recusada")
check(not cc.command_is_valid({**base, "type": "message",
                               "text": "x" * 201}, "dev1", now)[0],
      "mensagem >200 recusada")

# --- confirmacao tem de ser o nome DESTE PC ---
fake_confirm = {**base, "type": "restart", "confirm": "Outro",
                "deviceName": "Outro"}
check(not cc.command_is_valid(fake_confirm, "dev1", now,
                              "PC do Miguel")[0],
      "confirm inventada (bate consigo) recusada")
check(cc.command_is_valid(
    {**base, "type": "restart", "confirm": "PC do Miguel",
     "deviceName": "PC do Miguel"}, "dev1", now, "PC do Miguel")[0],
    "confirm == nome real aceite")
check(not cc.command_is_valid(
    {**base, "type": "restart", "confirm": "",
     "deviceName": ""}, "dev1", now, "")[0],
    "confirm vazia recusada")


# --- poll_once com backend falso ---
class FakeBackend:
    def __init__(self, device, commands):
        self.device = device
        self.commands = commands
        self.acks = []
        self.heartbeats = 0

    def get_device(self):
        return self.device

    def list_pending(self):
        return list(self.commands)

    def patch_command(self, cid, status, result):
        self.acks.append((cid, status, result))

    def heartbeat(self):
        self.heartbeats += 1


def fresh_state():
    return {"uid": "u1", "refreshToken": "rt", "deviceId": "dev1",
            "deviceName": "PC do Miguel", "enabled": True,
            "lastHeartbeat": now}


ran = []
state = fresh_state()
backend = FakeBackend({"name": "PC do Miguel", "revoked": False}, [
    {"id": "c1", **real, "type": "ping"},
    {"id": "c2", **real, "type": "shell"},
    {"id": "c3", **real, "targetDeviceId": "outro"},
    {"id": "c4", **real, "createdAt": cc.rfc3339(now - 9999)},
])
summary = cc.poll_once(state, backend,
                       execute_fn=lambda c: ran.append(c["id"]) or "pong",
                       save_fn=lambda: None, now=now)
check(ran == ["c1"], "poll executa so o ping valido")
check(("c1", "done", "pong") in backend.acks, "ack done com resultado")
check(any(a[0] == "c2" and a[1] == "failed" for a in backend.acks),
      "shell marcado failed, nao executado")
check(not any(a[0] == "c3" for a in backend.acks),
      "comando de outro PC intocado")
check(any(a[0] == "c4" and a[1] == "expired" for a in backend.acks),
      "expirado marcado expired")
check(state["executedIds"] == ["c1"], "id executado registado")

# Segunda passagem com o mesmo comando ainda pending (ack perdido):
# nunca re-executa.
backend2 = FakeBackend({"name": "PC do Miguel"},
                       [{"id": "c1", **real, "type": "ping"}])
cc.poll_once(state, backend2,
             execute_fn=lambda c: ran.append("REPETIU") or "x",
             save_fn=lambda: None, now=now)
check(ran == ["c1"], "nunca executa duas vezes")

# Destrutivo: ack ANTES de executar.
order = []
state3 = fresh_state()
backend3 = FakeBackend({"name": "PC do Miguel"}, [
    {"id": "c9", **real, "type": "restart",
     "confirm": "PC do Miguel", "deviceName": "PC do Miguel"}])
orig_patch = backend3.patch_command
backend3.patch_command = lambda *a: (order.append("ack"),
                                     orig_patch(*a))[1]
cc.poll_once(state3, backend3,
             execute_fn=lambda c: order.append("exec") or "ok",
             save_fn=lambda: None, now=now)
check(order == ["ack", "exec"], "restart: ack antes de executar")

# Revogado / removido: para sem executar nem listar.
for device, key in (({"revoked": True}, "revogado"), (None, "removido")):
    b = FakeBackend(device, [{"id": "c1", **real}])
    s = cc.poll_once(fresh_state(), b,
                     execute_fn=lambda c: ran.append("X") or "x",
                     save_fn=lambda: None, now=now)
    check(s[key] and not b.acks, f"dispositivo {key}: para tudo")
check(ran == ["c1"], "revogado/removido nao executou nada")

# expired com regras antigas (patch expired recusado) -> failed.
class OldRulesBackend(FakeBackend):
    def patch_command(self, cid, status, result):
        if status == "expired":
            raise cc.ControloError("Servidor respondeu 403: rules")
        super().patch_command(cid, status, result)


b = OldRulesBackend({"name": "PC do Miguel"},
                    [{"id": "c4", **real,
                      "createdAt": cc.rfc3339(now - 9999)}])
cc.poll_once(fresh_state(), b, execute_fn=lambda c: "x",
             save_fn=lambda: None, now=now)
check(b.acks and b.acks[0][1] == "failed"
      and "expirado" in b.acks[0][2],
      "regras antigas: expired cai para failed")

# --- payloads Firestore reais (HTTP falso) ---
calls = []


def fake_http(url, payload=None, headers=None, method=None,
              form=False):
    calls.append({"url": url, "payload": payload,
                  "headers": headers, "method": method,
                  "form": form})
    if "securetoken" in url:
        return {"id_token": "idt", "expires_in": "3600",
                "refresh_token": "rt2"}
    if ":runQuery" in url:
        return [{"document": {
            "name": "projects/p/databases/(default)/documents/"
                    "users/u1/remoteCommands/abc",
            "fields": {"type": {"stringValue": "ping"},
                       "status": {"stringValue": "pending"},
                       "targetDeviceId": {"stringValue": "dev1"},
                       "createdAt": {"timestampValue": iso}}}}]
    return {}


state4 = fresh_state()
backend4 = cc.Backend(state4, http=fake_http,
                      save_fn=lambda: None)
backend4.register_device()
reg = calls[-1]
check(reg["method"] == "PATCH"
      and "/users/u1/devices/dev1?" in reg["url"]
      and "updateMask.fieldPaths=name" in reg["url"],
      "register_device PATCH devices/{id} com updateMask")
check("revoked" not in reg["url"]
      and "revoked" not in json.dumps(reg["payload"])
      and "trusted" not in json.dumps(reg["payload"]),
      "register nunca escreve revoked/trusted")
check(set(reg["payload"]["fields"])
      == {"name", "lastSeen", "activated", "osVersion"},
      "register so name/lastSeen/activated/osVersion")
check(state4["refreshToken"] == "rt2",
      "refresh token rodado fica guardado")

pending = backend4.list_pending()
q = calls[-1]
check(q["url"].endswith("/users/u1:runQuery")
      and pending[0]["id"] == "abc"
      and pending[0]["createdAt"] == iso,
      "list_pending runQuery + unwrap timestampValue")
filters = q["payload"]["structuredQuery"]["where"][
    "compositeFilter"]["filters"]
check([f["fieldFilter"]["field"]["fieldPath"] for f in filters]
      == ["targetDeviceId", "status"],
      "query filtra deviceId + pending")

backend4.patch_command("abc", "done", "pong")
ack = calls[-1]
check(ack["method"] == "PATCH"
      and "/remoteCommands/abc?" in ack["url"]
      and "updateMask.fieldPaths=status" in ack["url"]
      and "updateMask.fieldPaths=result" in ack["url"]
      and "updateMask.fieldPaths=completedAt" in ack["url"]
      and "type" not in ack["url"].split("?")[1],
      "ack PATCH so status/result/completedAt")
check("timestampValue" in ack["payload"]["fields"]["completedAt"],
      "completedAt e timestamp")

# --- sign_in / entrar: palavra-passe nunca guardada ---
session = cc.sign_in("a@b.pt", "segredo", http=lambda *a, **k: {
    "localId": "u9", "refreshToken": "rt9", "email": "a@b.pt"})
check(session == {"uid": "u9", "refreshToken": "rt9"},
      "sign_in devolve so uid+refreshToken")

with tempfile.TemporaryDirectory() as tmp:
    os.environ["CAO_CONTROLO_STATE"] = str(
        pathlib.Path(tmp) / "controlo.json")

    def entrar_http(url, payload=None, headers=None, method=None,
                    form=False):
        if "signInWithPassword" in url:
            assert payload["password"] == "segredo"
            return {"localId": "u9", "refreshToken": "rt9"}
        if "securetoken" in url:
            return {"id_token": "idt", "expires_in": "3600"}
        if method == "PATCH":
            return {}
        raise cc.ControloError("Servidor respondeu 404: not found")

    rc = cc.cmd_entrar(["entrar", "a@b.pt"], http=entrar_http,
                       getpass_fn=lambda prompt: "segredo")
    saved = json.loads(pathlib.Path(
        os.environ["CAO_CONTROLO_STATE"]).read_text())
    check(rc == 0 and saved["uid"] == "u9"
          and saved["refreshToken"] == "rt9"
          and saved["deviceId"].startswith("cao-"),
          "entrar guarda uid+refreshToken+deviceId")
    check("segredo" not in json.dumps(saved)
          and "password" not in saved and "email" not in saved,
          "entrar nao guarda palavra-passe nem email")
    mode = stat.S_IMODE(os.stat(
        os.environ["CAO_CONTROLO_STATE"]).st_mode)
    check(mode == 0o600, "estado chmod 600")

    # Revogado no Shield: entrar recusa e nao guarda sessao nova.
    def revoked_http(url, payload=None, headers=None, method=None,
                     form=False):
        if "signInWithPassword" in url:
            return {"localId": "u9", "refreshToken": "rtNOVO"}
        if "securetoken" in url:
            return {"id_token": "idt", "expires_in": "3600"}
        return {"fields": {"revoked": {"booleanValue": True},
                           "name": {"stringValue": "PC do Miguel"}}}

    rc = cc.cmd_entrar(["entrar", "a@b.pt"], http=revoked_http,
                       getpass_fn=lambda prompt: "segredo")
    saved = json.loads(pathlib.Path(
        os.environ["CAO_CONTROLO_STATE"]).read_text())
    check(rc == 1 and saved["refreshToken"] == "rt9",
          "entrar em PC revogado recusa sem guardar token novo")
    del os.environ["CAO_CONTROLO_STATE"]

check(cc.FIREBASE["apiKey"] and cc.FIREBASE["projectId"]
      == "pixelcloudarchive", "apiKey publica do cao-pixelcloud")
check(len(cc.ALLOWLIST) == 12, "allowlist de 12 acoes")

print(f"\n{passed}/{passed} OK")
