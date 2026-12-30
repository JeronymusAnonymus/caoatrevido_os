#!/usr/bin/env python3
"""Confirma, depois de publicar, que as regras AO VIVO são as do repo.

Corre dentro do GitHub Actions (workflow firebase-rules.yml), com a
conta de serviço guardada só como secret do Miguel. Lê:
- Firestore: GET firebaserules.googleapis.com/v1/projects/<p>/
  releases/cloud.firestore -> ruleset -> source, compara SHA-256
  com site/firestore.rules.
- RTDB: GET https://<instância>.firebaseio.com/.settings/rules.json
  com token OAuth, compara o JSON normalizado com
  site/realtime-database.rules.json.

Nunca imprime a chave nem o token: só linhas, hashes curtos e
anotações ::error:: com a permissão em falta, quando a API a nomeia.
Sem rede/credenciais (uso local) sai com erro claro — não finge.
"""
import hashlib
import json
import os
import re
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PROJECT = "pixelcloudarchive"
RTDB_INSTANCE = "pixelcloudarchive-default-rtdb"
PERMISSION_RE = re.compile(
    r"\b(firebaserules|firebasedatabase|serviceusage|firebase|"
    r"resourcemanager)\.[\w]+\.[\w]+\b")


def sha256(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def normalize_rtdb(text: str) -> str:
    """JSON canónico: a Console pode reformatar; comparamos conteúdo."""
    return json.dumps(json.loads(text), sort_keys=True,
                      separators=(",", ":"))


def annotation_error(message: str) -> None:
    print("::error title=Regras Firebase::%s" % message)


def name_missing_permission(error_text: str) -> str:
    found = PERMISSION_RE.search(error_text or "")
    if found:
        return ("permissão em falta: %s — dá à conta de serviço a "
                "role correspondente (ver site/firebase-rules-"
                "workflow.txt)" % found.group(0))
    if "PERMISSION_DENIED" in (error_text or "") or "403" in (error_text or ""):
        return ("403 PERMISSION_DENIED sem permissão nomeada — "
                "confirma as roles da conta de serviço no guia")
    return "erro sem permissão nomeada — vê o log do passo anterior"


def access_token() -> str:
    """Token OAuth a partir de GOOGLE_APPLICATION_CREDENTIALS.
    Usa google-auth (instalado pelo workflow); nunca imprime nada."""
    try:
        import google.auth
        from google.auth.transport.requests import Request
    except ImportError:
        raise SystemExit(
            "google-auth em falta (pip install google-auth) — este "
            "script corre no workflow, não à mão sem credenciais.")
    credentials, _ = google.auth.default(scopes=[
        "https://www.googleapis.com/auth/cloud-platform",
        "https://www.googleapis.com/auth/firebase",
        "https://www.googleapis.com/auth/firebase.database",
        "https://www.googleapis.com/auth/userinfo.email",
    ])
    credentials.refresh(Request())
    return credentials.token


def http_get_json(url: str, token: str):
    request = urllib.request.Request(
        url, headers={"Authorization": "Bearer " + token})
    with urllib.request.urlopen(request, timeout=30) as response:
        return json.loads(response.read().decode("utf-8"))


def check_firestore(token: str) -> bool:
    repo_text = (ROOT / "site" / "firestore.rules").read_text(
        encoding="utf-8")
    release = http_get_json(
        "https://firebaserules.googleapis.com/v1/projects/%s/"
        "releases/cloud.firestore" % PROJECT, token)
    ruleset_name = release.get("rulesetName", "")
    ruleset = http_get_json(
        "https://firebaserules.googleapis.com/v1/%s" % ruleset_name,
        token)
    files = ruleset.get("source", {}).get("files", [])
    live_text = files[0].get("content", "") if files else ""
    same = sha256(live_text) == sha256(repo_text)
    print("Firestore ao vivo: %d linhas · sha256 %s… · repo %s… · %s"
          % (live_text.count("\n"), sha256(live_text)[:16],
             sha256(repo_text)[:16], "IGUAL ✓" if same else "DIFERENTE ✗"))
    if not same:
        annotation_error(
            "Firestore ao vivo difere do repo — a publicação não "
            "aterrou ou alguém publicou outra versão na Console.")
    return same


def check_rtdb(token: str) -> bool:
    repo_text = (ROOT / "site" / "realtime-database.rules.json") \
        .read_text(encoding="utf-8")
    live = http_get_json(
        "https://%s.firebaseio.com/.settings/rules.json" % RTDB_INSTANCE,
        token)
    live_text = json.dumps(live)
    same = normalize_rtdb(live_text) == normalize_rtdb(repo_text)
    print("RTDB ao vivo: sha256(norm) %s… · repo %s… · %s"
          % (sha256(normalize_rtdb(live_text))[:16],
             sha256(normalize_rtdb(repo_text))[:16],
             "IGUAL ✓" if same else "DIFERENTE ✗"))
    if not same:
        annotation_error(
            "RTDB ao vivo difere do repo — a publicação não aterrou "
            "ou alguém publicou outra versão na Console.")
    return same


def main(argv) -> int:
    if not os.environ.get("GOOGLE_APPLICATION_CREDENTIALS"):
        annotation_error(
            "GOOGLE_APPLICATION_CREDENTIALS em falta — sem a conta "
            "de serviço (secret do Miguel) não há verificação.")
        return 2
    try:
        token = access_token()
        results = []
        if "--so-rtdb" not in argv:
            results.append(check_firestore(token))
        if "--so-firestore" not in argv:
            results.append(check_rtdb(token))
    except SystemExit:
        raise
    except Exception as exc:  # nunca imprimir token/chave
        annotation_error(name_missing_permission(str(exc)))
        return 1
    return 0 if all(results) else 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
