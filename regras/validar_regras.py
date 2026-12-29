#!/usr/bin/env python3
"""Valida as regras Firebase do C_A OS antes de publicar.

Fonte de verdade (repo): site/firestore.rules (Firestore) e
site/realtime-database.rules.json (Realtime Database). O manifest
site/regras-manifest.json regista a versão publicada (linhas +
SHA-256) para o painel admin comparar repo vs publicado.

Uso:  python3 regras/validar_regras.py [--manifest]
Sem --manifest só valida sintaxe/armadilhas; com --manifest também
reporta repo vs publicado registado (diferente não é erro: o repo
pode estar à frente, à espera de o Miguel colar/publicar).
Não usa rede, não pede credenciais, não publica nada.
"""
import hashlib
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FIRESTORE = ROOT / "site" / "firestore.rules"
RTDB = ROOT / "site" / "realtime-database.rules.json"
MANIFEST = ROOT / "site" / "regras-manifest.json"


def sha256(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def strip_comments_strings(text: str) -> str:
    text = re.sub(r"//[^\n]*", "", text)
    text = re.sub(r"'(?:[^'\\]|\\.)*'", "''", text)
    text = re.sub(r'"(?:[^"\\]|\\.)*"', '""', text)
    return text


def function_bodies(code: str):
    """(nome, corpo) de cada function ... { ... } com chavetas."""
    for m in re.finditer(r"function\s+(\w+)\s*\([^)]*\)\s*\{", code):
        depth, i = 1, m.end()
        while i < len(code) and depth:
            depth += {"{": 1, "}": -1}.get(code[i], 0)
            i += 1
        yield m.group(1), code[m.end():i - 1]


def validate_firestore(text: str) -> list:
    errors = []
    if "rules_version = '2';" not in text:
        errors.append("Firestore: falta rules_version = '2';")
    if "service cloud.firestore" not in text:
        errors.append("Firestore: falta service cloud.firestore")
    code = strip_comments_strings(text)
    if code.count("{") != code.count("}"):
        errors.append("Firestore: chavetas desbalanceadas (%d/%d)"
                      % (code.count("{"), code.count("}")))
    # (parênteses não se contam: strings/comentários têm parênteses)
    # Armadilha conhecida: funções Firestore NÃO podem ter `if`
    # (só expressões com &&, || e ternário ?:).
    for name, body in function_bodies(code):
        if re.search(r"\bif\s*\(", body):
            errors.append("Firestore: function %s() usa if — proibido "
                          "nas regras (usa &&/||/?:)" % name)
        # let x = ...; return ...; É válido (rules v2); var/const não.
        if re.search(r"\b(var|const)\b", body):
            errors.append("Firestore: function %s() usa var/const — "
                          "nas regras usa-se let" % name)
    # allow get: if true pode ser intencional (ex.: verificar se um
    # username existe). Escrita aberta nunca.
    if re.search(r"allow\s+[^:;]*(write|create|update|delete)"
                 r"[^:;]*:\s*if\s+true\s*;", code):
        errors.append("Firestore: escrita aberta (allow ... if true)")
    for needle, why in (
            ("function adminUid()", "adminUid() em falta"),
            ("match /museMessages/{messageId}", "canal Muse em falta"),
            ("isOwner(userId) && isAdmin()", "canal Muse sem gate admin"),
            ("match /pixgram", "coleções Pixpixelgram em falta")):
        if needle not in text:
            errors.append("Firestore: " + why)
    return errors


def validate_rtdb(text: str) -> list:
    errors = []
    try:
        data = json.loads(text)
    except ValueError as exc:
        return ["RTDB: JSON inválido (%s)" % exc]
    rules = data.get("rules")
    if not isinstance(rules, dict):
        return ["RTDB: falta objeto rules na raiz"]
    if rules.get(".read") is True or rules.get(".write") is True:
        errors.append("RTDB: raiz aberta (.read/.write true)")
    for key in ("groups", "chat", "presence", "reports",
                "hackWarnings", "publicStats"):
        if key not in rules:
            errors.append("RTDB: falta %s" % key)
    return errors


def main(argv) -> int:
    errors = []
    infos = []
    for path, validator, label in (
            (FIRESTORE, validate_firestore, "Firestore"),
            (RTDB, validate_rtdb, "RTDB")):
        if not path.is_file():
            errors.append("%s: ficheiro em falta %s" % (label, path))
            continue
        text = path.read_text(encoding="utf-8")
        errors += validator(text)
        infos.append((label, path, text))
        print("%s: %d linhas · sha256 %s"
              % (label, text.count("\n"), sha256(text)[:16] + "…"))
    if "--manifest" in argv:
        manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
        for label, _path, text in infos:
            entry = manifest["published"][label.lower()]
            same = (entry["lines"] == text.count("\n")
                    and entry["sha256"] == sha256(text))
            print("%s vs publicado registado: %s (publicado: %d linhas, %s)"
                  % (label, "IGUAL ✓" if same else
                     "DIFERENTE — repo por publicar ou manifest por atualizar",
                     entry["lines"], entry.get("publishedAt", "?")))
    if errors:
        print("\nERROS:")
        for error in errors:
            print(" -", error)
        return 1
    print("Regras OK ✓ (sintaxe/armadilhas%s)"
          % (" + manifest" if "--manifest" in argv else ""))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
