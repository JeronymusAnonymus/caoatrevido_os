#!/usr/bin/env python3
"""C_A Terminal Portatil USB (31 dez 2026) — so para o Miguel.

Corre de uma pen em Windows/Linux/macOS sem instalar (Python 3).
Login Firebase com aprovacao 2FA na fila ownerApprovals (Shortcut
iPhone/app). Comandos de dono so para a conta admin e so depois
de aprovacao. Dados na pen apenas cifrados (cofre PBKDF2 +
ChaCha20 + HMAC); password nunca guardada; token de sessao so em
memoria, refresh token so dentro do cofre cifrado e apenas se o
Miguel optar por sincronizar perfil. Sessao cloud (v1.4): todas
as pens auto-sync cifrado; ao fechar, sync final verificado e
so depois apaga dados locais; ao abrir restaura da cloud.
Sem autorun. Kapês nao entra
neste pacote. cao-remover (v1.5): backup cloud opcional
verificado + escrever REMOVER apaga so os ficheiros
conhecidos do terminal; outros ficheiros da pen ficam.
"""
import base64, getpass, hashlib, hmac, io, json, os, secrets, shlex, shutil
import sys, time, urllib.parse, urllib.request, urllib.error, zipfile
from pathlib import Path

BASE = Path(__file__).resolve().parent
CFG = json.loads((BASE / "config-publica.json").read_text())
VAULT = BASE / "dados" / "cofre.json"
FLAG_KEYS = ["registos", "mensagens", "downloads", "comunidade", "loja"]
# Sites PROPRIOS apenas (27.12.68): manutencao fecha a propria
# porta com banner honesto. Nunca terceiros/DDoS.
SITE_KEYS = ["caos", "pixlet", "pixpixelgram", "pixelcloud",
             "launcher", "ca-studios", "pixelcorp", "mirobots"]
VERSAO = "1.5.0"
UPDATE_BASE = CFG.get("updateBaseUrl",
    "https://jeronymusanonymus.github.io/caoatrevido_os/downloads/terminal-usb/")
UPDATE_FILES = ["cao_terminal.py", "config-publica.json", "C_A-Terminal.bat",
                "C_A-Terminal.command", "GUIA-PEN.txt", "test_terminal.py",
                "versao.json"]

# ---------- cofre cifrado (stdlib) ----------
def _chacha20(key, nonce, data):
    def rot(v, c): return ((v << c) | (v >> (32 - c))) & 0xFFFFFFFF
    def qr(x, a, b, c, d):
        x[a] = (x[a] + x[b]) & 0xFFFFFFFF; x[d] = rot(x[d] ^ x[a], 16)
        x[c] = (x[c] + x[d]) & 0xFFFFFFFF; x[b] = rot(x[b] ^ x[c], 12)
        x[a] = (x[a] + x[b]) & 0xFFFFFFFF; x[d] = rot(x[d] ^ x[a], 8)
        x[c] = (x[c] + x[d]) & 0xFFFFFFFF; x[b] = rot(x[b] ^ x[c], 7)
    const = [0x61707865, 0x3320646E, 0x79622D32, 0x6B206574]
    kw = [int.from_bytes(key[i:i+4], "little") for i in range(0, 32, 4)]
    nw = [int.from_bytes(nonce[i:i+4], "little") for i in range(0, 12, 4)]
    out = bytearray()
    for counter in range((len(data) + 63) // 64):
        st = const + kw + [counter] + nw
        work = st[:]
        for _ in range(10):
            qr(work,0,4,8,12); qr(work,1,5,9,13); qr(work,2,6,10,14); qr(work,3,7,11,15)
            qr(work,0,5,10,15); qr(work,1,6,11,12); qr(work,2,7,8,13); qr(work,3,4,9,14)
        block = b"".join(((work[i]+st[i]) & 0xFFFFFFFF).to_bytes(4, "little") for i in range(16))
        chunk = data[counter*64:(counter+1)*64]
        out += bytes(a ^ b for a, b in zip(chunk, block))
    return bytes(out)

def vault_save(pin, data):
    salt = secrets.token_bytes(16); nonce = secrets.token_bytes(12)
    key = hashlib.pbkdf2_hmac("sha256", pin.encode(), salt, 310_000, 64)
    plain = json.dumps(data).encode()
    cipher = _chacha20(key[:32], nonce, plain)
    tag = hmac.new(key[32:], salt + nonce + cipher, hashlib.sha256).hexdigest()
    VAULT.parent.mkdir(exist_ok=True)
    VAULT.write_text(json.dumps({
        "v": 1, "salt": base64.b64encode(salt).decode(),
        "nonce": base64.b64encode(nonce).decode(),
        "cipher": base64.b64encode(cipher).decode(), "tag": tag}))
    try: os.chmod(VAULT, 0o600)
    except OSError: pass

def vault_load(pin):
    raw = json.loads(VAULT.read_text())
    salt = base64.b64decode(raw["salt"]); nonce = base64.b64decode(raw["nonce"])
    cipher = base64.b64decode(raw["cipher"])
    key = hashlib.pbkdf2_hmac("sha256", pin.encode(), salt, 310_000, 64)
    tag = hmac.new(key[32:], salt + nonce + cipher, hashlib.sha256).hexdigest()
    if not hmac.compare_digest(tag, raw["tag"]):
        raise ValueError("PIN errado ou cofre alterado")
    return json.loads(_chacha20(key[:32], nonce, cipher))

# ---------- rede (injetavel nos testes) ----------
def http_json(method, url, body=None, token=None):
    req = urllib.request.Request(url, method=method)
    data = None
    if body is not None:
        data = json.dumps(body).encode()
        req.add_header("Content-Type", "application/json")
    if token: req.add_header("Authorization", "Bearer " + token)
    try:
        with urllib.request.urlopen(req, data=data, timeout=20) as r:
            txt = r.read().decode()
            return r.status, json.loads(txt) if txt else None
    except urllib.error.HTTPError as e:
        txt = e.read().decode()
        try: return e.code, json.loads(txt)
        except Exception: return e.code, {"error": txt[:200]}

def rtdb_url(path, token):
    """RTDB REST: ID token vai em ?auth= (Bearer da 401 Unauthorized)."""
    return f"{CFG['databaseURL']}{path}.json?auth={urllib.parse.quote(token, safe='')}"

# ---------- atualizacao (cao-update) ----------
def _ver_tuple(v):
    try: return tuple(int(x) for x in str(v).split("."))
    except Exception: return (0,)

def http_bytes(url):
    req = urllib.request.Request(url, headers={"User-Agent": "C_A-Terminal-USB/" + VERSAO})
    with urllib.request.urlopen(req, timeout=30) as r:
        data = r.read(2_000_001)
    if len(data) > 2_000_000: raise ValueError("Ficheiro demasiado grande")
    return data

def verificar_update(fetch=http_bytes, base=UPDATE_BASE):
    """Le manifesto oficial; devolve (versao_nova_ou_None, manifesto)."""
    man = json.loads(fetch(base + "atualizacao.json").decode())
    nova = man.get("versao", "")
    return (nova if _ver_tuple(nova) > _ver_tuple(VERSAO) else None), man

def aplicar_update(fetch=http_bytes, base=UPDATE_BASE, destino=BASE,
                   reiniciar=None, confirmar=None):
    """Descarrega, verifica SHA-256, backup dados/cofre+antigos,
    substitui so ficheiros permitidos (nunca dados/), reinicia."""
    nova, man = verificar_update(fetch, base)
    if not nova:
        print(f"Ja tens a versao mais recente ({VERSAO})."); return False
    print(f"Nova versao {nova} (atual {VERSAO}).")
    if confirmar is not None and not confirmar(nova):
        print("Cancelado."); return False
    hashes = man.get("sha256", {})
    baixados = {}
    for nome in UPDATE_FILES:
        if nome not in hashes: raise ValueError("Manifesto sem SHA de " + nome)
        data = fetch(base + nome)
        if hashlib.sha256(data).hexdigest() != hashes[nome]:
            raise ValueError("SHA-256 nao coincide: " + nome + " (nada alterado)")
        baixados[nome] = data
    destino = Path(destino)
    stamp = time.strftime("%Y%m%d-%H%M%S")
    backup = destino / "dados" / ("backup-" + stamp)
    backup.mkdir(parents=True, exist_ok=True)
    cofre = destino / "dados" / "cofre.json"
    if cofre.exists(): shutil.copy2(cofre, backup / "cofre.json")
    for nome in UPDATE_FILES:
        antigo = destino / nome
        if antigo.exists(): shutil.copy2(antigo, backup / nome)
    for nome, data in baixados.items():
        tmp = destino / (nome + ".novo")
        tmp.write_bytes(data); os.replace(tmp, destino / nome)
    print(f"Atualizado para {nova}. Backup em dados/backup-{stamp}/ "
          "(cofre intacto). A reiniciar…")
    if reiniciar: reiniciar()
    else: os.execv(sys.executable, [sys.executable, str(destino / "cao_terminal.py")])
    return True


# ---------- cao-flush (apagar dados da pen, com seguranca) ----------
# NUNCA sem escrever FLUSH. Apaga SO o conteudo de dados/ dentro da
# pasta do terminal — nunca a pen inteira nem outros ficheiros.
# Opcao cloud: backup CIFRADO (PIN) para a PixelCloud da conta,
# upload verificado (meta + chunks + SHA-256) ANTES de apagar.
FLUSH_CHUNK = 700_000          # bytes/chunk (regras: string <= 1M b64)
FLUSH_MAX = 10 * 1024 * 1024   # limite PixelCloud por ficheiro

def _encrypt_bytes(pin, plain):
    salt = secrets.token_bytes(16); nonce = secrets.token_bytes(12)
    key = hashlib.pbkdf2_hmac("sha256", pin.encode(), salt, 310_000, 64)
    cipher = _chacha20(key[:32], nonce, plain)
    tag = hmac.new(key[32:], salt + nonce + cipher, hashlib.sha256).hexdigest()
    return json.dumps({"v": 1, "tipo": "cao-flush-backup",
        "salt": base64.b64encode(salt).decode(),
        "nonce": base64.b64encode(nonce).decode(),
        "cipher": base64.b64encode(cipher).decode(), "tag": tag}).encode()

def _dados_dir(base):
    base = Path(base).resolve()
    dados = base / "dados"
    if dados.is_symlink():
        raise ValueError("dados/ e um atalho (symlink) — recusado")
    if dados.resolve().parent != base:
        raise ValueError("dados/ fora da pasta do terminal — recusado")
    return dados

def _bundle_dados(dados):
    """ZIP em memoria com tudo dentro de dados/ (caminhos relativos)."""
    buf = io.BytesIO(); n = 0
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for p in sorted(dados.rglob("*")):
            if p.is_symlink() or not p.is_file(): continue
            z.write(p, p.relative_to(dados).as_posix()); n += 1
    return buf.getvalue(), n

def _firestore_doc(uid, doc):
    return (f"https://firestore.googleapis.com/v1/projects/{CFG['projectId']}"
            f"/databases/(default)/documents/users/{uid}/sync/{doc}")

def flush_backup_cloud(term, dados, pin):
    """Cifra dados/ e envia para a PixelCloud; verifica e devolve
    (fileId, sha256, n_ficheiros). Qualquer falha levanta excecao
    e NADA e apagado."""
    if not term.session:
        raise ValueError("Backup cloud precisa de sessao (cao-conta entrar)")
    if len(pin) < 6: raise ValueError("PIN curto (6+)")
    bundle, n = _bundle_dados(dados)
    if n == 0: return None, None, 0
    blob = _encrypt_bytes(pin, bundle)
    if len(blob) > FLUSH_MAX:
        raise ValueError("Backup maior que 10 MB (limite PixelCloud) — "
                         "nada apagado; usa sem-cloud se quiseres mesmo")
    sha = hashlib.sha256(blob).hexdigest()
    file_id = "flush-" + secrets.token_hex(8)
    chunks = [blob[i:i+FLUSH_CHUNK] for i in range(0, len(blob), FLUSH_CHUNK)]
    uid, tok = term.session["uid"], term.session["token"]
    for i, ch in enumerate(chunks):
        body = {"fields": {
            "kind": {"stringValue": "pixelcloud-data"},
            "fileId": {"stringValue": file_id},
            "index": {"integerValue": str(i)},
            "data": {"stringValue": base64.b64encode(ch).decode()}}}
        st, _ = term.http("PATCH", _firestore_doc(uid, f"pc-data-{file_id}-{i}"),
                          body, tok)
        if st != 200: raise ValueError(f"Upload chunk {i} recusado ({st})")
    stamp = time.strftime("%Y%m%d-%H%M%S")
    meta = {"fields": {
        "kind": {"stringValue": "pixelcloud-meta"},
        "name": {"stringValue": f"cao-flush-backup-{stamp}.caenc"},
        "size": {"integerValue": str(len(blob))},
        "type": {"stringValue": "application/octet-stream"},
        "folder": {"stringValue": "terminal-usb"},
        "chunks": {"integerValue": str(len(chunks))},
        "uploadedAt": {"integerValue": str(term.now())},
        "sha256": {"stringValue": sha}, "hash": {"stringValue": sha},
        "dataId": {"stringValue": file_id},
        "codec": {"stringValue": "raw"},
        "storedSize": {"integerValue": str(len(blob))},
        "syncedBy": {"stringValue": "terminal-usb"}}}
    st, _ = term.http("PATCH", _firestore_doc(uid, f"pc-meta-{file_id}"), meta, tok)
    if st != 200: raise ValueError(f"Upload meta recusado ({st})")
    # verificar: reler meta + todos os chunks e conferir SHA-256
    st, got = term.http("GET", _firestore_doc(uid, f"pc-meta-{file_id}"), None, tok)
    f = (got or {}).get("fields", {}) if st == 200 else {}
    if f.get("sha256", {}).get("stringValue") != sha:
        raise ValueError("Verificacao cloud falhou (meta) — nada apagado")
    back = bytearray()
    for i in range(len(chunks)):
        st, got = term.http("GET", _firestore_doc(uid, f"pc-data-{file_id}-{i}"),
                            None, tok)
        f = (got or {}).get("fields", {}) if st == 200 else {}
        try: back += base64.b64decode(f["data"]["stringValue"])
        except Exception:
            raise ValueError(f"Verificacao cloud falhou (chunk {i}) — nada apagado")
    if hashlib.sha256(bytes(back)).hexdigest() != sha:
        raise ValueError("Verificacao cloud falhou (SHA) — nada apagado")
    return file_id, sha, n

def cao_flush(term, base=BASE, confirmar=None, cloud=None, pin=None):
    """confirmar: funcao()->texto escrito; cloud: True/False/None(perguntar);
    pin: PIN backup (None = pedir). Devolve True se apagou."""
    dados = _dados_dir(base)
    files = [p for p in dados.rglob("*") if p.is_file() and not p.is_symlink()] \
        if dados.exists() else []
    total = sum(p.stat().st_size for p in files)
    print(f"cao-flush: {len(files)} ficheiro(s) em dados/ ({total} bytes).")
    print("Apaga SO dados/ do terminal. A pen e os outros ficheiros ficam.")
    if cloud is None:
        cloud = input("Backup cifrado para a PixelCloud antes? (s/n): ") \
            .strip().lower() in ("s", "sim", "y")
    escrita = confirmar() if confirmar else input("Escreve FLUSH para apagar: ")
    if escrita != "FLUSH":
        print("Cancelado — nada apagado, nada enviado."); return False
    file_id = sha = None; n = 0
    if cloud:
        if pin is None:
            pin = getpass.getpass("PIN do backup cifrado (6+, guarda-o): ")
        file_id, sha, n = flush_backup_cloud(term, dados, pin)
        if file_id:
            print(f"Backup cloud verificado: {file_id} sha256={sha[:16]}…")
        else:
            print("dados/ vazio — sem backup necessario.")
    # apagar conteudo de dados/ (pasta fica, vazia)
    apagados = 0
    if dados.exists():
        for p in sorted(dados.iterdir()):
            if p.is_symlink() or p.is_file():
                p.unlink(); apagados += 1
            elif p.is_dir():
                shutil.rmtree(p); apagados += 1
    dados.mkdir(exist_ok=True)
    term.session = None; term.profile = {}; term.cloud = None
    # auditoria local (fora de dados/, sem segredos)
    try:
        with open(Path(base) / ".cao-flush-audit.log", "a") as fh:
            fh.write(json.dumps({"em": int(time.time()), "ficheiros": len(files),
                "bytes": total, "cloud": bool(file_id), "fileId": file_id,
                "sha256": sha}) + "\n")
    except OSError: pass
    print(f"Flush feito: dados/ limpo ({apagados} item(ns)), sessao terminada.")
    return True


# ---------- cao-remover (tirar o terminal da pen) ----------
# Miguel 31 dez 2026: depois do flush, eliminar tambem o script.
# So com escrever REMOVER. Backup cloud opcional VERIFICADO antes.
# Apaga SO nomes conhecidos do Terminal USB dentro da sua pasta —
# nunca outros ficheiros da pen, nunca a pen inteira.
TERMINAL_FILES = ["cao_terminal.py", "config-publica.json",
    "C_A-Terminal.bat", "C_A-Terminal.command", "GUIA-PEN.txt",
    "test_terminal.py", "versao.json", "atualizacao.json",
    ".cao-flush-audit.log", ".cao-device-id", ".cao-sync-pendente.json"]
TERMINAL_DIRS = ["dados", "dados-restaurar-tmp", "__pycache__", "python"]

def cao_remover(term, base=BASE, confirmar=None, cloud=None, pin=None):
    """confirmar: funcao()->texto; cloud: True/False/None(perguntar).
    Devolve True se removeu. Falha de backup = nada apagado."""
    base = Path(base).resolve()
    if base.parent == base:
        raise ValueError("Pasta do terminal invalida (raiz) — recusado")
    if not (base / "cao_terminal.py").is_file() or \
            not (base / "config-publica.json").is_file():
        raise ValueError("Isto nao parece a pasta do Terminal USB — recusado")
    dados = _dados_dir(base)
    presentes = [n for n in TERMINAL_FILES + TERMINAL_DIRS
                 if (base / n).exists() or (base / n).is_symlink()]
    outros = [p.name for p in sorted(base.iterdir())
              if p.name not in TERMINAL_FILES + TERMINAL_DIRS]
    print("cao-remover: apaga so o Terminal USB desta pasta:")
    print("  " + ", ".join(presentes))
    if outros:
        print(f"  FICAM intactos ({len(outros)}): " + ", ".join(outros[:12])
              + ("…" if len(outros) > 12 else ""))
    if cloud is None:
        cloud = input("Backup cifrado dos dados para a PixelCloud antes? (s/n): ") \
            .strip().lower() in ("s", "sim", "y")
    escrita = confirmar() if confirmar else \
        input("Escreve REMOVER para tirar o terminal da pen: ")
    if escrita != "REMOVER":
        print("Cancelado — nada apagado, nada enviado."); return False
    if cloud:
        if pin is None:
            pin = getpass.getpass("PIN do backup cifrado (6+, guarda-o): ")
        file_id, sha, n = flush_backup_cloud(term, dados, pin)
        if file_id:
            print(f"Backup cloud verificado: {file_id} sha256={sha[:16]}…")
        else:
            print("dados/ vazio — sem backup necessario.")
    if term.session:
        try: term.audit("terminal-usb removido da pen (cao-remover)")
        except Exception: pass
    term.session = None; term.profile = {}; term.cloud = None
    apagados = []
    # diretorios primeiro, script por ultimo
    for nome in TERMINAL_DIRS:
        alvo = base / nome
        if alvo.is_symlink():
            alvo.unlink(); apagados.append(nome)
        elif alvo.is_dir():
            shutil.rmtree(alvo); apagados.append(nome + "/")
    for nome in TERMINAL_FILES:
        if nome == "cao_terminal.py": continue
        alvo = base / nome
        if alvo.is_symlink() or alvo.is_file():
            alvo.unlink(); apagados.append(nome)
    script = base / "cao_terminal.py"
    if script.is_symlink() or script.is_file():
        script.unlink(); apagados.append("cao_terminal.py")
    restantes = [p.name for p in base.iterdir()] if base.exists() else []
    if not restantes:
        try: base.rmdir()
        except OSError: pass
    print(f"Terminal removido ({len(apagados)} item(ns)). " +
          (f"Ficaram na pasta: {', '.join(restantes)}." if restantes
           else "Pasta vazia removida."))
    print("Para voltar a usar: descarrega outra vez do site (Downloads).")
    return True

# ---------- sessao cloud auto-sync (v1.4.0) ----------
# Todas as pens: login 2FA + PIN cloud -> restaura dados/ cifrados
# da PixelCloud (pc-meta/pc-data-terminal-session), auto-sync apos
# cada comando, lock entre pens, conflito por SHA. Ao fechar: sync
# final VERIFICADO e so depois apaga dados/ local. Offline/falha:
# aviso + marcador pendente, NUNCA apaga antes de sync confirmado.
CLOUD_ID = "terminal-session"
CLOUD_LOCK_TTL = 15 * 60 * 1000

def _decrypt_bytes(pin, blob):
    raw = json.loads(blob)
    salt = base64.b64decode(raw["salt"]); nonce = base64.b64decode(raw["nonce"])
    cipher = base64.b64decode(raw["cipher"])
    key = hashlib.pbkdf2_hmac("sha256", pin.encode(), salt, 310_000, 64)
    tag = hmac.new(key[32:], salt + nonce + cipher, hashlib.sha256).hexdigest()
    if not hmac.compare_digest(tag, raw["tag"]):
        raise ValueError("PIN cloud errado ou dados alterados")
    return _chacha20(key[:32], nonce, cipher)

def _device_id(base):
    f = Path(base) / ".cao-device-id"
    try:
        v = f.read_text().strip()
        if v: return v
    except OSError: pass
    v = "pen-" + secrets.token_hex(6)
    try: f.write_text(v + "\n")
    except OSError: pass
    return v

def _pending_marker(base):
    return Path(base) / ".cao-sync-pendente.json"

def _bundle_hash(dados):
    bundle, _ = _bundle_dados(dados)
    return hashlib.sha256(bundle).hexdigest(), bundle

def _cloud_meta(term):
    uid, tok = term.session["uid"], term.session["token"]
    st, got = term.http("GET", _firestore_doc(uid, f"pc-meta-{CLOUD_ID}"), None, tok)
    if st == 404: return None
    if st != 200: raise ValueError(f"Cloud recusou leitura ({st})")
    return (got or {}).get("fields", {})

def _cloud_lock(term, device, force=False):
    """True se lock e nosso; False se outra pen ativa (nao forcado)."""
    uid, tok = term.session["uid"], term.session["token"]
    url = _firestore_doc(uid, "terminal-session-lock")
    st, got = term.http("GET", url, None, tok)
    f = (got or {}).get("fields", {}) if st == 200 else {}
    dono = f.get("device", {}).get("stringValue", "")
    expira = int(f.get("expiresAt", {}).get("integerValue", "0") or 0)
    if dono and dono != device and expira > term.now() and not force:
        return False
    body = {"fields": {
        "device": {"stringValue": device},
        "heartbeat": {"integerValue": str(term.now())},
        "expiresAt": {"integerValue": str(term.now() + CLOUD_LOCK_TTL)}}}
    st, _ = term.http("PATCH", url, body, tok)
    if st != 200: raise ValueError(f"Lock cloud recusado ({st})")
    return True

def _cloud_unlock(term, device):
    uid, tok = term.session["uid"], term.session["token"]
    url = _firestore_doc(uid, "terminal-session-lock")
    body = {"fields": {"device": {"stringValue": device},
        "heartbeat": {"integerValue": str(term.now())},
        "expiresAt": {"integerValue": "0"}}}
    try: term.http("PATCH", url, body, tok)
    except Exception: pass

def cloud_upload(term, base=BASE):
    """Upload cifrado de dados/ + verificacao SHA. Conflito se outra
    pen sincronizou desde a nossa base. Levanta em falha (nada apaga)."""
    if not term.session or not term.cloud:
        raise ValueError("Sessao cloud nao ligada")
    if term.cloud.get("read_only"):
        raise ValueError("Outra pen tem a sessao (so leitura) — nao sincronizo")
    dados = _dados_dir(base); dados.mkdir(exist_ok=True)
    _, bundle = _bundle_hash(dados)
    blob = _encrypt_bytes(term.cloud["pin"], bundle)
    if len(blob) > FLUSH_MAX:
        raise ValueError("Dados >10 MB (limite PixelCloud) — sync recusado")
    sha = hashlib.sha256(blob).hexdigest()
    meta = _cloud_meta(term)
    atual = meta.get("sha256", {}).get("stringValue") if meta else None
    if atual and term.cloud.get("base_sha") and atual != term.cloud["base_sha"]:
        raise ValueError("Conflito: outra pen sincronizou entretanto — "
                         "fecha sem apagar e reabre para restaurar")
    if atual == sha:
        term.cloud["base_sha"] = sha; return sha
    uid, tok = term.session["uid"], term.session["token"]
    chunks = [blob[i:i+FLUSH_CHUNK] for i in range(0, len(blob), FLUSH_CHUNK)] or [b""]
    for i, ch in enumerate(chunks):
        body = {"fields": {"kind": {"stringValue": "pixelcloud-data"},
            "fileId": {"stringValue": CLOUD_ID},
            "index": {"integerValue": str(i)},
            "data": {"stringValue": base64.b64encode(ch).decode()}}}
        st, _ = term.http("PATCH", _firestore_doc(uid, f"pc-data-{CLOUD_ID}-{i}"), body, tok)
        if st != 200: raise ValueError(f"Sync chunk {i} recusado ({st})")
    meta_body = {"fields": {"kind": {"stringValue": "pixelcloud-meta"},
        "name": {"stringValue": "cao-terminal-sessao.caenc"},
        "size": {"integerValue": str(len(blob))},
        "type": {"stringValue": "application/octet-stream"},
        "folder": {"stringValue": "terminal-usb"},
        "chunks": {"integerValue": str(len(chunks))},
        "uploadedAt": {"integerValue": str(term.now())},
        "sha256": {"stringValue": sha}, "hash": {"stringValue": sha},
        "dataId": {"stringValue": CLOUD_ID}, "codec": {"stringValue": "raw"},
        "storedSize": {"integerValue": str(len(blob))},
        "syncedBy": {"stringValue": "terminal-usb"}}}
    st, _ = term.http("PATCH", _firestore_doc(uid, f"pc-meta-{CLOUD_ID}"), meta_body, tok)
    if st != 200: raise ValueError(f"Sync meta recusado ({st})")
    # verificar relendo meta + chunks
    got = _cloud_meta(term)
    if not got or got.get("sha256", {}).get("stringValue") != sha:
        raise ValueError("Verificacao sync falhou (meta)")
    back = bytearray()
    for i in range(len(chunks)):
        st, doc = term.http("GET", _firestore_doc(uid, f"pc-data-{CLOUD_ID}-{i}"), None, tok)
        f = (doc or {}).get("fields", {}) if st == 200 else {}
        try: back += base64.b64decode(f["data"]["stringValue"])
        except Exception: raise ValueError(f"Verificacao sync falhou (chunk {i})")
    if hashlib.sha256(bytes(back)).hexdigest() != sha:
        raise ValueError("Verificacao sync falhou (SHA)")
    term.cloud["base_sha"] = sha
    term.cloud["dirty_hash"] = _bundle_hash(dados)[0]
    try: _pending_marker(base).unlink()
    except OSError: pass
    return sha


def _cloud_verify_pin(term):
    """Confirma PIN decifrando a sessao cloud atual (sem tocar local)."""
    meta = _cloud_meta(term)
    if not meta: return
    n = int(meta.get("chunks", {}).get("integerValue", "0") or 0)
    uid, tok = term.session["uid"], term.session["token"]
    back = bytearray()
    for i in range(n):
        st, doc = term.http("GET", _firestore_doc(uid, f"pc-data-{CLOUD_ID}-{i}"), None, tok)
        f = (doc or {}).get("fields", {}) if st == 200 else {}
        try: back += base64.b64decode(f["data"]["stringValue"])
        except Exception: raise ValueError(f"Download sessao falhou (chunk {i})")
    _decrypt_bytes(term.cloud["pin"], bytes(back))  # levanta se PIN errado

def cloud_restore(term, base=BASE):
    """Descarrega+decifra para dados/. False se ainda nao ha sessao
    cloud. So substitui local depois de decifrar com sucesso."""
    meta = _cloud_meta(term)
    if not meta: return False
    sha = meta.get("sha256", {}).get("stringValue", "")
    n = int(meta.get("chunks", {}).get("integerValue", "0") or 0)
    uid, tok = term.session["uid"], term.session["token"]
    back = bytearray()
    for i in range(n):
        st, doc = term.http("GET", _firestore_doc(uid, f"pc-data-{CLOUD_ID}-{i}"), None, tok)
        f = (doc or {}).get("fields", {}) if st == 200 else {}
        try: back += base64.b64decode(f["data"]["stringValue"])
        except Exception: raise ValueError(f"Download sessao falhou (chunk {i})")
    if hashlib.sha256(bytes(back)).hexdigest() != sha:
        raise ValueError("Sessao cloud corrompida (SHA) — local intacto")
    bundle = _decrypt_bytes(term.cloud["pin"], bytes(back))
    dados = _dados_dir(base)
    tmp = Path(base) / "dados-restaurar-tmp"
    if tmp.exists(): shutil.rmtree(tmp)
    tmp.mkdir()
    total = 0
    with zipfile.ZipFile(io.BytesIO(bundle)) as z:
        for info in z.infolist():
            nome = info.filename
            if nome.startswith("/") or ".." in Path(nome).parts:
                shutil.rmtree(tmp); raise ValueError("Sessao cloud com caminho invalido")
            total += info.file_size
            if total > FLUSH_MAX:
                shutil.rmtree(tmp); raise ValueError("Sessao cloud demasiado grande")
            z.extract(info, tmp)
    # swap so agora
    if dados.exists(): shutil.rmtree(dados)
    tmp.rename(dados)
    term.cloud["base_sha"] = sha
    term.cloud["dirty_hash"] = _bundle_hash(dados)[0]
    return True

def _apagar_dados_local(base):
    dados = _dados_dir(base)
    if dados.exists():
        for p in sorted(dados.iterdir()):
            if p.is_symlink() or p.is_file(): p.unlink()
            elif p.is_dir(): shutil.rmtree(p)
    dados.mkdir(exist_ok=True)


class Terminal:
    def __init__(self, http=http_json, sleep=time.sleep, now=lambda: int(time.time()*1000)):
        self.http, self.sleep, self.now = http, sleep, now
        self.session = None; self.profile = {}; self.cloud = None


    def cloud_open(self, pin, base=BASE, force=False):
        """Liga sessao cloud: lock, pendente primeiro, restaura."""
        if len(pin) < 6: raise ValueError("PIN cloud curto (6+)")
        device = _device_id(base)
        self.cloud = {"pin": pin, "device": device, "base_sha": None,
                      "dirty_hash": None, "read_only": False}
        if not _cloud_lock(self, device, force=force):
            self.cloud["read_only"] = True
            print("AVISO: outra pen tem a sessao cloud aberta. "
                  "Esta fica SO LEITURA (nao sincroniza nem apaga). "
                  "Fecha a outra ou usa: cao-sync forcar")
            return False
        marker = _pending_marker(base)
        if marker.exists():
            try: motivo = json.loads(marker.read_text()).get("motivo", "")
            except Exception: motivo = ""
            if motivo.startswith("Conflito"):
                self.cloud["read_only"] = True
                print("AVISO: conflito pendente — outra pen sincronizou. "
                      "Local intacto, nada enviado. Guarda copia "
                      "(cao-flush cloud) e depois cao-sync forcar.")
                return False
            print("Sync pendente desta pen — a enviar antes de restaurar…")
            _cloud_verify_pin(self)  # PIN errado nunca sobrescreve
            meta = _cloud_meta(self)
            self.cloud["base_sha"] = meta.get("sha256", {}).get("stringValue") if meta else None
            cloud_upload(self, base)
            print("Pendente sincronizado e verificado.")
            return True
        if cloud_restore(self, base):
            print("Sessao cloud restaurada para esta pen.")
        else:
            print("Primeira sessao cloud: a enviar dados atuais…")
            cloud_upload(self, base)
        return True

    def cloud_sync_now(self, base=BASE, quiet=False):
        if not self.cloud or self.cloud.get("read_only"): return False
        dados = _dados_dir(base); dados.mkdir(exist_ok=True)
        h, _ = _bundle_hash(dados)
        if h == self.cloud.get("dirty_hash"):
            _cloud_lock(self, self.cloud["device"])  # heartbeat
            return True
        try:
            cloud_upload(self, base)
            if not quiet: print("Auto-sync cloud verificado.")
            return True
        except Exception as e:
            try: _pending_marker(base).write_text(json.dumps(
                {"em": int(time.time()), "motivo": str(e)[:160]}))
            except OSError: pass
            print(f"AVISO sync: {e} — dados FICAM na pen (pendente).")
            return False

    def cloud_close(self, base=BASE):
        """Fecha: sync final verificado -> apaga local -> unlock.
        Falha/offline: aviso, mantem local, devolve False."""
        if not self.cloud: return True
        if self.cloud.get("read_only"):
            print("Sessao so-leitura: nada sincronizado nem apagado.")
            self.cloud = None; return True
        try:
            cloud_upload(self, base)
        except Exception as e:
            try: _pending_marker(base).write_text(json.dumps(
                {"em": int(time.time()), "motivo": str(e)[:160]}))
            except OSError: pass
            print(f"AVISO: sync final falhou ({e}). Dados NAO apagados — "
                  "ficam na pen e sincronizam na proxima abertura.")
            return False
        _apagar_dados_local(base)
        _cloud_unlock(self, self.cloud["device"])
        self.cloud = None
        print("Sessao cloud guardada e verificada; dados locais apagados.")
        return True

    def login(self, email, password):
        url = ("https://identitytoolkit.googleapis.com/v1/accounts:"
               f"signInWithPassword?key={CFG['apiKey']}")
        st, data = self.http("POST", url, {"email": email, "password": password,
                                           "returnSecureToken": True})
        if st != 200 or not data or "idToken" not in data:
            raise ValueError("Login recusado")
        self.session = {"token": data["idToken"], "uid": data["localId"],
                        "refresh": data.get("refreshToken", ""), "email": email}
        return self.session

    @property
    def is_admin(self):
        return bool(self.session) and self.session["uid"] == CFG["adminUid"]

    def request_approval(self, kind, title, summary, timeout_s=300):
        """Cria pedido ownerApprovals e espera decisao Shortcut/app."""
        if not self.session: raise ValueError("Sem sessao")
        now = self.now()
        payload = {"kind": kind, "title": title[:80], "summaryPt": summary[:240],
                   "contentHash": hashlib.sha256(
                       f"{kind}:{title}:{now}:{secrets.token_hex(8)}".encode()).hexdigest(),
                   "status": "pending", "createdAt": now,
                   "expiresAt": now + 600_000}
        rid = "usb-" + secrets.token_hex(10)
        st, data = self.http("PUT", rtdb_url(f"/ownerApprovals/{rid}", self.session["token"]),
                             payload)
        if st != 200:
            detalhe = (data or {}).get("error", "") if isinstance(data, dict) else ""
            raise ValueError(f"Fila 2FA recusou ({st} {detalhe})".strip())
        waited = 0
        while waited < timeout_s:
            st, cur = self.http("GET", rtdb_url(f"/ownerApprovals/{rid}", self.session["token"]))
            if st == 200 and cur and cur.get("status") == "decided":
                return cur.get("decision") == "approve"
            self.sleep(3); waited += 3
        return False

    def require_owner(self, action):
        if not self.is_admin:
            raise ValueError("Comando so do Miguel (@cao_atrevido)")
        print("Aprova no Shortcut/app (2FA)…")
        if not self.request_approval("painel_dono", "Terminal USB — " + action,
                                     "O terminal portatil pede: " + action):
            raise ValueError("Nao aprovado no 2FA")

    def flags(self):
        url = (f"https://firestore.googleapis.com/v1/projects/{CFG['projectId']}"
               "/databases/(default)/documents/systemFlags/current")
        st, data = self.http("GET", url, None, self.session["token"] if self.session else None)
        fields = (data or {}).get("fields", {}) if st == 200 else {}
        out = {k: fields.get(k, {}).get("booleanValue", True) for k in FLAG_KEYS}
        out["emergencia"] = fields.get("emergencia", {}).get("booleanValue", False)
        out["manutencao"] = fields.get("manutencao", {}).get("booleanValue", False)
        sites = fields.get("sites", {}).get("mapValue", {}).get("fields", {})
        out["sites"] = {k: sites.get(k, {}).get("booleanValue", False)
                        for k in SITE_KEYS}
        if out["manutencao"]:
            out["sites"] = {k: True for k in SITE_KEYS}
        out["aviso"] = fields.get("aviso", {}).get("stringValue", "")
        return out

    def set_flags(self, changes):
        cur = self.flags(); cur.update(changes)
        fields = {k: {"booleanValue": bool(cur[k])}
                  for k in FLAG_KEYS + ["emergencia", "manutencao"]}
        fields["sites"] = {"mapValue": {"fields": {
            k: {"booleanValue": bool(cur.get("sites", {}).get(k, False))}
            for k in SITE_KEYS}}}
        fields["aviso"] = {"stringValue": str(cur.get("aviso", ""))[:280]}
        fields["atualizadoEm"] = {"integerValue": str(self.now())}
        url = (f"https://firestore.googleapis.com/v1/projects/{CFG['projectId']}"
               "/databases/(default)/documents/systemFlags/current")
        st, _ = self.http("PATCH", url, {"fields": fields}, self.session["token"])
        if st != 200: raise ValueError(f"Flags recusadas ({st})")
        return cur

    def audit(self, acao):
        url = (f"https://firestore.googleapis.com/v1/projects/{CFG['projectId']}"
               "/databases/(default)/documents/ownerPanelAudit")
        body = {"fields": {
            "acao": {"stringValue": acao[:200]},
            "origem": {"stringValue": "terminal-usb"},
            "em": {"integerValue": str(self.now())}}}
        try: self.http("POST", url, body, self.session["token"])
        except Exception: pass  # auditoria best-effort

    def run(self, line):
        parts = shlex.split(line)
        if not parts: return True
        cmd, args = parts[0], parts[1:]
        try:
            if cmd in ("ajuda", "help", "?"):
                print(__doc__.split("Kapês")[0])
                print("cao-conta entrar|estado|sair · cao-dono estado|flags|"
                      "emergencia on/off|manutencao <site|todos> on/off|"
                      "anuncio <texto>|stats · sites: " + ",".join(SITE_KEYS) + " · "
                      "cao-perfil sincronizar · cao-cofre criar|abrir · "
                      "cao-update [verificar] · "
                      "cao-flush [cloud|sem-cloud|remover] · cao-remover [cloud|sem-cloud] · cao-sync estado|agora|forcar · sair")
            elif cmd == "sair":
                self.cloud_close(); self.session = None; return False
            elif cmd == "cao-sync":
                if args[:1] == ["estado"]:
                    print("Cloud:", "ligada" if self.cloud else "desligada",
                          "| so-leitura:", bool(self.cloud and self.cloud.get("read_only")),
                          "| pendente:", _pending_marker(BASE).exists())
                elif args[:1] == ["agora"]:
                    if not self.cloud: raise ValueError("Entra primeiro (cao-conta entrar)")
                    self.cloud_sync_now()
                elif args[:1] == ["forcar"]:
                    if not self.session: raise ValueError("Entra primeiro")
                    pin = getpass.getpass("PIN cloud: ")
                    self.cloud_open(pin, force=True)
                else: print("cao-sync estado|agora|forcar")
            elif cmd == "cao-conta" and args[:1] == ["entrar"]:
                email = input("Email C_A: ").strip()
                pw = getpass.getpass("Password (nunca guardada): ")
                self.login(email, pw)
                print("Aprova o login no Shortcut/app (2FA)…")
                if not self.request_approval("login", "Login — Terminal USB",
                                             "Terminal portatil quer entrar."):
                    self.session = None; print("Login recusado no 2FA."); return True
                print("Entrou" + (" (dono)" if self.is_admin else "") + ".")
                pin = getpass.getpass(
                    "PIN cloud auto-sync (6+, vazio = sem cloud): ")
                if pin:
                    try: self.cloud_open(pin)
                    except Exception as e:
                        self.cloud = None
                        print(f"AVISO cloud: {e} — sessao sem auto-sync, "
                              "dados locais nao serao apagados ao fechar.")
                else:
                    print("Sem cloud: dados ficam na pen ao fechar.")
            elif cmd == "cao-conta" and args[:1] == ["estado"]:
                print("Sessao:", self.session["email"] if self.session else "nenhuma",
                      "| dono:", self.is_admin)
            elif cmd == "cao-conta" and args[:1] == ["sair"]:
                self.cloud_close(); self.session = None
                print("Sessao terminada (token so em memoria).")
            elif cmd == "cao-dono" and args[:1] == ["estado"]:
                self.require_owner("estado"); print(self.flags())
            elif cmd == "cao-dono" and args[:1] == ["flags"]:
                self.require_owner("flags"); print(self.flags())
            elif cmd == "cao-dono" and args[:1] == ["emergencia"]:
                on = args[1:2] == ["on"]
                if on and input("Escreve EMERGENCIA: ") != "EMERGENCIA":
                    print("Cancelado."); return True
                self.require_owner("emergencia " + ("on" if on else "off"))
                ch = {"emergencia": on,
                      "aviso": "Modo de emergencia ativo." if on else ""}
                if on: ch.update({k: False for k in ("registos","mensagens","downloads")})
                print(self.set_flags(ch))
            elif cmd == "cao-dono" and args[:1] == ["manutencao"]:
                site = args[1] if len(args) > 1 else ""
                on = args[2:3] == ["on"]
                if site != "todos" and site not in SITE_KEYS:
                    print("Site proprio invalido. Opcoes: todos," + ",".join(SITE_KEYS))
                    return True
                if input("Escreve EMERGENCIA: ") != "EMERGENCIA":
                    print("Cancelado."); return True
                self.require_owner(f"manutencao {site} " + ("on" if on else "off"))
                cur = self.flags()
                if site == "todos":
                    cur["manutencao"] = on
                    cur["sites"] = {k: on for k in SITE_KEYS}
                    cur["aviso"] = ("Modo de manutencao ativo nos sites C_A. Voltamos ja."
                                    if on else "")
                else:
                    cur["sites"][site] = on
                    if not on: cur["manutencao"] = False
                print(self.set_flags(cur))
                self.audit(f"manutencao {site} " + ("on" if on else "off"))
            elif cmd == "cao-dono" and args[:1] == ["anuncio"]:
                texto = " ".join(args[1:])[:280]
                self.require_owner("anuncio"); print(self.set_flags({"aviso": texto}))
            elif cmd == "cao-dono" and args[:1] == ["stats"]:
                self.require_owner("stats")
                st, data = self.http("GET", rtdb_url("/ownerApprovals", self.session["token"]))
                n = len(data) if st == 200 and isinstance(data, dict) else 0
                print({"flags": self.flags(), "pedidos2FA": n})
            elif cmd in ("cao-update", "update"):
                if args[:1] == ["verificar"]:
                    nova, _ = verificar_update()
                    print("Nova versao:", nova) if nova else print(
                        f"Ja tens a versao mais recente ({VERSAO}).")
                else:
                    aplicar_update(confirmar=lambda v:
                        input(f"Atualizar para {v}? Escreve SIM: ") == "SIM")
            elif cmd == "cao-flush" and args[:1] == ["remover"]:
                cloud = True if args[1:2] == ["cloud"] else \
                    False if args[1:2] == ["sem-cloud"] else None
                if cao_remover(self, cloud=cloud): return False
            elif cmd == "cao-remover":
                cloud = True if args[:1] == ["cloud"] else \
                    False if args[:1] == ["sem-cloud"] else None
                if cao_remover(self, cloud=cloud): return False
            elif cmd == "cao-flush":
                cloud = True if args[:1] == ["cloud"] else \
                    False if args[:1] == ["sem-cloud"] else None
                cao_flush(self, cloud=cloud)
            elif cmd == "cao-perfil" and args[:1] == ["sincronizar"]:
                if not self.session: raise ValueError("Entra primeiro")
                pin = getpass.getpass("PIN do cofre (6+): ")
                if len(pin) < 6: raise ValueError("PIN curto")
                vault_save(pin, {"email": self.session["email"],
                                 "uid": self.session["uid"],
                                 "refresh": self.session["refresh"],
                                 "perfil": self.profile})
                print("Perfil guardado CIFRADO na pen.")
            elif cmd == "cao-cofre" and args[:1] in (["criar"], ["abrir"]):
                pin = getpass.getpass("PIN do cofre: ")
                if args[0] == "criar":
                    vault_save(pin, {"perfil": {}}); print("Cofre criado cifrado.")
                else:
                    data = vault_load(pin); self.profile = data.get("perfil", {})
                    print("Cofre aberto. Perfil:", self.profile or "(vazio)")
            else:
                print("Comando desconhecido. Escreve: ajuda")
        except Exception as e:
            print("Erro:", e)
        return True

def main():
    print("C_A Terminal Portatil USB — escreve ajuda")
    term = Terminal()
    if len(sys.argv) > 1:
        term.run(" ".join(sys.argv[1:])); return
    while True:
        try: line = input("cao> ")
        except (EOFError, KeyboardInterrupt):
            print(); term.cloud_close(); break
        if not term.run(line): break
        term.cloud_sync_now(quiet=True)

if __name__ == "__main__":
    main()
