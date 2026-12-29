#!/usr/bin/env bash
# Compila iso-setup/setup.exe (Win32 puro, sem Python) com mingw-w64.
# Uso: ./build-setup.sh [pasta-saida]   (defeito: iso-setup/build/)
# Deterministico onde da: sem timestamp PE, sem caminhos locais,
# SOURCE_DATE_EPOCH respeitado. Sem assinatura self-signed (parece
# duvidoso e nao cala o SmartScreen): ou SignPath, ou por assinar.
set -euo pipefail
# Erro visivel nas anotacoes do GitHub Actions (o tail do log corta):
trap 'echo "::error::build-setup.sh falhou na linha $LINENO: $BASH_COMMAND"' ERR
cd "$(dirname "$0")"
OUT="${1:-$PWD/build}"
CC="${MINGW_CC:-x86_64-w64-mingw32-gcc}"
WINDRES="${MINGW_WINDRES:-x86_64-w64-mingw32-windres}"
command -v "$CC" >/dev/null || {
  echo "Erro: falta $CC (sudo apt install gcc-mingw-w64-x86-64)" >&2; exit 1; }
command -v "$WINDRES" >/dev/null || {
  echo "Erro: falta $WINDRES (sudo apt install binutils-mingw-w64-x86-64)" >&2; exit 1; }
mkdir -p "$OUT"
export SOURCE_DATE_EPOCH="${SOURCE_DATE_EPOCH:-1767225600}"
"$WINDRES" -O coff -o "$OUT/setup-res.o" setup.rc
"$CC" -O2 -s -mwindows -municode -fno-ident -Wdate-time \
  -Wl,--no-insert-timestamp -Wl,--build-id=none \
  -o "$OUT/setup.exe" setup.c "$OUT/setup-res.o" -lshell32
rm -f "$OUT/setup-res.o"
# Verificacao PE minima: MZ + metadados de versao presentes.
python3 - "$OUT/setup.exe" <<'PY'
import sys
data = open(sys.argv[1], "rb").read()
assert data[:2] == b"MZ", "setup.exe sem cabecalho MZ"
for needle in ("C_A Studios", "C_A OS", "setup.exe"):
    assert needle.encode("utf-16le") in data, f"metadado em falta: {needle}"
print(f"setup.exe OK: {len(data)} bytes, metadados C_A Studios/C_A OS presentes")
PY
( cd "$OUT" && sha256sum setup.exe > SHA256SUMS-setup.txt )
cat "$OUT/SHA256SUMS-setup.txt"
