#!/usr/bin/env python3
"""Divide regras em partes seguras para colar no telemóvel.

O telemóvel corta cópias com ~20 000 caracteres (observado a
29 dez 2026: erro EOF/linha 371). Partes de no máximo 9 500
caracteres, cortadas em fins de linha, colam-se por ordem na
Firebase Console e só se publica depois da última parte.

Uso:
  python3 regras/dividir_regras.py            # escreve partes/
  python3 regras/dividir_regras.py --verificar # prova que as
      partes, juntas por ordem, reconstroem o original exato

Firestore: cada parte leva um cabeçalho-comentário
"// PARTE i/N — ..." (comentário válido nas regras).
RTDB: JSON não leva cabeçalho (comentários não são JSON); a ordem
está no nome do ficheiro e nas instruções.
"""
import hashlib
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MAX_CHARS = 9500
SOURCES = (
    ("firestore", ROOT / "site" / "firestore.rules", True),
    ("rtdb", ROOT / "site" / "realtime-database.rules.json", False),
)


def split_parts(text: str, header: bool, label: str) -> list:
    """Parte o texto em bocados <= MAX_CHARS em fins de linha.
    Juntar os bocados (sem cabeçalhos) == texto original."""
    lines = text.splitlines(keepends=True)
    chunks, current = [], ""
    for line in lines:
        if current and len(current) + len(line) > MAX_CHARS:
            chunks.append(current)
            current = ""
        current += line
    if current:
        chunks.append(current)
    total = len(chunks)
    parts = []
    for i, chunk in enumerate(chunks, 1):
        head = ""
        if header:
            head = ("// PARTE %d/%d — %s (colar por ordem, publicar "
                    "só no fim)\n" % (i, total, label))
        parts.append(head + chunk)
    return parts


def strip_header(part: str) -> str:
    if part.startswith("// PARTE "):
        return part.split("\n", 1)[1]
    return part


def rebuild(parts: list) -> str:
    return "".join(strip_header(p) for p in parts)


def main(argv) -> int:
    out_dir = Path(argv[argv.index("--saida") + 1]) if "--saida" in argv \
        else ROOT / "regras" / "partes"
    verify_only = "--verificar" in argv
    ok = True
    for label, path, header in SOURCES:
        text = path.read_text(encoding="utf-8")
        parts = split_parts(text, header, path.name)
        rebuilt = rebuild(parts)
        same = rebuilt == text
        digest = hashlib.sha256(text.encode("utf-8")).hexdigest()[:16]
        print("%s: %d linhas · %d caracteres · sha256 %s… · %d partes "
              "(máx %d caracteres) · reconstrução %s"
              % (label, text.count("\n"), len(text), digest,
                 len(parts), max(len(p) for p in parts),
                 "EXATA ✓" if same else "FALHOU ✗"))
        ok = ok and same and all(len(p) <= MAX_CHARS + 80 for p in parts)
        if not verify_only:
            folder = out_dir / label
            folder.mkdir(parents=True, exist_ok=True)
            for i, part in enumerate(parts, 1):
                name = "PARTE-%d-de-%d.txt" % (i, len(parts))
                (folder / name).write_text(part, encoding="utf-8")
            print("  escritas em %s" % folder)
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
