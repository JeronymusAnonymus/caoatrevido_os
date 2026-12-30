#!/usr/bin/env python3
"""Gera SHA256SUMS.txt + PROVENANCE.txt para uma release do C_A OS.

Uso:
    python3 signing/gerar-sha256sums.py <pasta-ou-ficheiros...> \
        [--saida PASTA] [--versao 27.12.52]

- Escreve SHA256SUMS.txt no formato "hash  nome" (compativel com
  sha256sum -c e com leitura manual no Windows).
- Escreve PROVENANCE.txt com commit (GITHUB_SHA ou git local),
  workflow/run (variaveis do GitHub Actions, se existirem),
  compilador/ferramentas declaradas por quem chama (--ferramenta)
  e a lista de ficheiros com tamanhos. Sem segredos, nunca.
- Determinista: ordena por nome, sem timestamps do relogio local
  (usa SOURCE_DATE_EPOCH se estiver definido).
"""
import argparse
import hashlib
import os
import subprocess
import sys


def sha256_of(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def git_commit():
    env = os.environ.get("GITHUB_SHA")
    if env:
        return env
    try:
        out = subprocess.run(
            ["git", "rev-parse", "HEAD"], capture_output=True, text=True,
            timeout=10)
        if out.returncode == 0:
            return out.stdout.strip()
    except Exception:
        pass
    return "desconhecido (fora do GitHub Actions e sem git)"


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("alvos", nargs="+", help="ficheiros ou pastas")
    ap.add_argument("--saida", default=".", help="pasta de saida")
    ap.add_argument("--versao", default=os.environ.get("CA_OS_VERSION", ""))
    ap.add_argument("--ferramenta", action="append", default=[],
                    help="ex.: 'mingw-w64 gcc 13' (repetivel)")
    args = ap.parse_args()

    files = []
    for alvo in args.alvos:
        if os.path.isdir(alvo):
            for nome in sorted(os.listdir(alvo)):
                p = os.path.join(alvo, nome)
                if os.path.isfile(p) and nome not in (
                        "SHA256SUMS.txt", "PROVENANCE.txt"):
                    files.append(p)
        elif os.path.isfile(alvo):
            files.append(alvo)
        else:
            print(f"ERRO: nao existe: {alvo}", file=sys.stderr)
            return 1
    if not files:
        print("ERRO: nenhum ficheiro para resumir.", file=sys.stderr)
        return 1
    files.sort(key=lambda p: os.path.basename(p))

    os.makedirs(args.saida, exist_ok=True)
    linhas = []
    detalhes = []
    for p in files:
        nome = os.path.basename(p)
        digest = sha256_of(p)
        linhas.append(f"{digest}  {nome}")
        detalhes.append(f"{nome}\t{os.path.getsize(p)} bytes\t{digest}")

    sums_path = os.path.join(args.saida, "SHA256SUMS.txt")
    with open(sums_path, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(linhas) + "\n")

    epoch = os.environ.get("SOURCE_DATE_EPOCH", "")
    prov = [
        "C_A OS - proveniencia do build / build provenance",
        f"versao: {args.versao or '(nao declarada)'}",
        f"commit: {git_commit()}",
        f"repositorio: {os.environ.get('GITHUB_REPOSITORY', 'JeronymusAnonymus/caoatrevido_os')}",
        f"workflow: {os.environ.get('GITHUB_WORKFLOW', '(local)')}",
        f"run_id: {os.environ.get('GITHUB_RUN_ID', '(local)')}",
        f"source_date_epoch: {epoch or '(nao definido)'}",
        "ferramentas: " + ("; ".join(args.ferramenta) or "(nao declaradas)"),
        "assinatura: por assinar ate aprovacao SignPath Foundation "
        "(ver CODE-SIGNING-POLICY.md); sem certificado self-signed",
        "",
        "ficheiros:",
        *detalhes,
    ]
    prov_path = os.path.join(args.saida, "PROVENANCE.txt")
    with open(prov_path, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(prov) + "\n")

    print(f"OK: {sums_path} ({len(files)} ficheiros)")
    print(f"OK: {prov_path}")
    for linha in linhas:
        print(linha)
    return 0


if __name__ == "__main__":
    sys.exit(main())
