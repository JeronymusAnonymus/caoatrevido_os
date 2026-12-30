#!/usr/bin/env python3
"""Valida as regras Firebase do C_A OS antes de publicar.

Fonte de verdade (repo): site/firestore.rules (Firestore) e
site/realtime-database.rules.json (Realtime Database). O manifest
site/regras-manifest.json regista repo + publicado (linhas +
SHA-256) para o painel admin comparar os dois.

Uso:  python3 regras/validar_regras.py [--manifest]
Sem --manifest só valida sintaxe/armadilhas; com --manifest também
reporta repo vs publicado registado (diferente não é erro: o repo
pode estar à frente, à espera de publicação aprovada pelo Miguel).
Não usa rede, não pede credenciais, não publica nada.

Armadilhas (lições reais, ver regras/README.md):
- Firestore e RTDB são linguagens diferentes: método do SDK cliente
  (doc(), where(), numChildren()...) não existe nas regras.
- RTDB matches() exige regex literal /.../, nunca string.
- RTDB: hasChildren([...]) + "$other": {".validate": false} exige um
  nó explícito por campo permitido, senão o $other rejeita os
  próprios campos bons (bug publicStats, corrigido 30 dez 2026).
- Firestore: caminho de documento tem nº par de segmentos depois de
  documents/; match com wildcard tem de ocupar o segmento todo e
  {x=**} só pode ser o último segmento.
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

# Métodos que existem nas regras Firestore (tipos: string, list, map,
# set, timestamp, duration, path). Qualquer outro .metodo() é erro:
# quase sempre é método do SDK cliente colado por engano.
FIRESTORE_METHODS = {
    "size", "keys", "hasAll", "hasAny", "hasOnly", "diff",
    "affectedKeys", "unchangedKeys", "matches", "split", "join",
    "lower", "upper", "trim", "replace", "toUtf8", "get",
    "union", "intersection", "difference", "isSubset",
    "year", "month", "day", "hours", "minutes", "seconds", "nanos",
    "date", "toMillis", "time",
}
# Funções globais das regras Firestore.
FIRESTORE_GLOBALS = {
    "get", "exists", "getAfter", "existsAfter", "debug",
    "timestamp", "duration", "path", "latlng", "math",
}
# Métodos que existem nas expressões RTDB.
RTDB_METHODS = {
    "child", "hasChild", "hasChildren", "val", "exists", "parent",
    "isString", "isNumber", "isBoolean", "beginsWith", "endsWith",
    "contains", "matches", "replace", "toLowerCase", "toUpperCase",
    "isFinite", "isNaN", "priority", "getPriority", "hasPriority",
}
# Nomes conhecidos que NÃO existem nestas linguagens (mensagem clara).
KNOWN_BAD = {
    "numChildren": "RTDB não tem numChildren() — limite de filhos "
                   "não dá para impor nas regras RTDB",
    "doc": "doc() é do SDK cliente, não das regras",
    "collection": "collection() é do SDK cliente, não das regras",
    "where": "where() é do SDK cliente, não das regras",
    "orderBy": "orderBy() é do SDK cliente, não das regras",
    "onSnapshot": "onSnapshot() é do SDK cliente, não das regras",
    "setDoc": "setDoc() é do SDK cliente, não das regras",
    "addDoc": "addDoc() é do SDK cliente, não das regras",
    "getDoc": "getDoc() é do SDK cliente, não das regras",
    "serverTimestamp": "serverTimestamp() é do SDK cliente",
    "arrayUnion": "arrayUnion() é do SDK cliente, não das regras",
}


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


def check_methods(code: str, allowed: set, label: str) -> list:
    errors = []
    for name in sorted(set(re.findall(r"\.(\w+)\s*\(", code))):
        if name in allowed:
            continue
        why = KNOWN_BAD.get(name, "método desconhecido nas regras %s"
                            % label)
        errors.append("%s: .%s() — %s" % (label, name, why))
    return errors


def check_match_paths(code: str) -> list:
    """Segmentos de cada match: wildcard ocupa o segmento todo,
    {x=**} só no fim, sem variáveis repetidas no mesmo caminho."""
    errors = []
    for m in re.finditer(r"match\s+(/[^\s{]+(?:\{[^}]*\}[^\s{]*)*)\s*\{",
                         code):
        path = m.group(1)
        segments = [s for s in path.split("/") if s]
        seen = set()
        for i, seg in enumerate(segments):
            var = re.fullmatch(r"\{(\w+)(=\*\*)?\}", seg)
            if "{" in seg or "}" in seg:
                if not var:
                    errors.append(
                        "Firestore: match %s — wildcard tem de ocupar "
                        "o segmento todo (%s)" % (path, seg))
                    continue
                if var.group(2) and i != len(segments) - 1:
                    errors.append(
                        "Firestore: match %s — {%s=**} só pode ser o "
                        "último segmento" % (path, var.group(1)))
                if var.group(1) in seen:
                    errors.append(
                        "Firestore: match %s — variável {%s} repetida"
                        % (path, var.group(1)))
                seen.add(var.group(1))
    return errors


def check_document_paths(code: str) -> list:
    """get()/exists() com caminho literal /databases/.../documents/...
    tem de apontar para documento: nº par de segmentos depois de
    documents/ (coleção/documento/coleção/documento...)."""
    errors = []
    for m in re.finditer(
            r"/databases/\$\([^)]*\)/documents((?:/[\w$(){}=*-]+)+)", code):
        segments = [s for s in m.group(1).split("/") if s]
        if len(segments) % 2 != 0:
            errors.append(
                "Firestore: caminho com %d segmentos depois de "
                "documents/ (%s) — documento precisa de nº par"
                % (len(segments), m.group(0)))
    return errors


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
    for name, body in function_bodies(code):
        if re.search(r"\bif\s*\(", body):
            errors.append("Firestore: function %s() usa if — proibido "
                          "nas regras (usa &&/||/?:)" % name)
        if re.search(r"\b(var|const)\b", body):
            errors.append("Firestore: function %s() usa var/const — "
                          "nas regras usa-se let" % name)
    if re.search(r"allow\s+[^:;]*(write|create|update|delete)"
                 r"[^:;]*:\s*if\s+true\s*;", code):
        errors.append("Firestore: escrita aberta (allow ... if true)")
    errors += check_methods(code, FIRESTORE_METHODS, "Firestore")
    # SDK cliente tambem aparece sem ponto: doc(...), collection(...)
    for name in ("doc", "collection", "where", "orderBy", "onSnapshot",
                 "setDoc", "addDoc", "getDoc", "serverTimestamp",
                 "arrayUnion"):
        if re.search(r"(?<![\w.])%s\s*\(" % name, code):
            errors.append("Firestore: %s() — %s" % (name, KNOWN_BAD[name]))
    errors += check_match_paths(code)
    errors += check_document_paths(code)
    for needle, why in (
            ("function adminUid()", "adminUid() em falta"),
            ("match /museMessages/{messageId}", "canal Muse em falta"),
            ("isOwner(userId) && isAdmin()", "canal Muse sem gate admin"),
            ("match /pixgram", "coleções Pixpixelgram em falta")):
        if needle not in text:
            errors.append("Firestore: " + why)
    return errors


def _rtdb_walk(node, path, errors, warnings):
    if not isinstance(node, dict):
        return
    for key in (".read", ".write", ".validate", ".indexOn"):
        expr = node.get(key)
        if isinstance(expr, str):
            errors += ["%s (%s): %s" % (path or "/", key, e)
                       for e in check_methods(expr, RTDB_METHODS, "RTDB")]
            # matches() só com regex literal: matches(/.../) — string
            # ou variável é rejeitado pela Console.
            for m in re.finditer(r"\.matches\(\s*([^)]*)\)", expr):
                arg = m.group(1).strip()
                if not (arg.startswith("/") and arg.endswith("/")):
                    errors.append(
                        "RTDB %s: matches(%s) — matches() exige regex "
                        "literal /.../; para padrão com variável usa "
                        "beginsWith()/endsWith()" % (path or "/", arg))
    validate = node.get(".validate")
    other = node.get("$other")
    other_closed = (isinstance(other, dict)
                    and other.get(".validate") is False)
    if isinstance(validate, str) and "hasChildren" in validate:
        fields = []
        m = re.search(r"hasChildren\(\[([^\]]*)\]\)", validate)
        if m:
            fields = re.findall(r"'([^']+)'|\"([^\"]+)\"", m.group(1))
            fields = [a or b for a, b in fields]
        explicit = {k for k in node if not k.startswith(".")}
        missing = [f for f in fields if f not in explicit]
        if missing and other_closed:
            errors.append(
                "RTDB %s: hasChildren %s com $other fechado mas sem "
                "nó explícito para %s — o $other rejeita esses "
                "campos bons" % (path or "/", fields, missing))
        elif missing:
            warnings.append(
                "RTDB %s: hasChildren %s sem nó explícito para %s e "
                "sem $other fechado — forma não fechada (campos "
                "extra passam)" % (path or "/", fields, missing))
    for key, child in node.items():
        if not key.startswith("."):
            _rtdb_walk(child, path + "/" + key, errors, warnings)


def validate_rtdb(text: str, warnings: list = None) -> list:
    errors = []
    if warnings is None:
        warnings = []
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
    _rtdb_walk(rules, "", errors, warnings)
    return errors


def main(argv) -> int:
    errors, warnings, infos = [], [], []
    for path, label in ((FIRESTORE, "Firestore"), (RTDB, "RTDB")):
        if not path.is_file():
            errors.append("%s: ficheiro em falta %s" % (label, path))
            continue
        text = path.read_text(encoding="utf-8")
        if label == "Firestore":
            errors += validate_firestore(text)
        else:
            errors += validate_rtdb(text, warnings)
        infos.append((label, path, text))
        print("%s: %d linhas · %d caracteres · sha256 %s"
              % (label, text.count("\n"), len(text), sha256(text)[:16] + "…"))
    for warning in warnings:
        print("AVISO: " + warning)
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
            repo = manifest.get("repo", {}).get(label.lower())
            if repo and repo.get("sha256") != sha256(text):
                errors.append(
                    "%s: manifest repo.sha256 desatualizado — corre "
                    "python3 regras/validar_regras.py --atualizar-manifest"
                    % label)
    if "--atualizar-manifest" in argv:
        manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
        for label, _path, text in infos:
            entry = manifest.setdefault("repo", {}).setdefault(
                label.lower(), {})
            entry["lines"] = text.count("\n")
            entry["chars"] = len(text)
            entry["sha256"] = sha256(text)
        MANIFEST.write_text(json.dumps(manifest, indent=2,
                                       ensure_ascii=False) + "\n",
                            encoding="utf-8")
        print("Manifest atualizado (secção repo).")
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
