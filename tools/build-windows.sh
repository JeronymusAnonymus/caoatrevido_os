#!/usr/bin/env bash
# Constroi C_A-Tools-Setup.exe em Linux (NSIS + Python Windows com tkinter).
# Python: python-build-standalone 3.12.7 (versao/hash fixos, igual ao
# instalador do C_A OS). Exe em tools/build/ (gitignored).
set -euo pipefail
cd "$(dirname "$0")"
BUILD="$PWD/build"; PAYLOAD="$BUILD/payload"; CACHE="$BUILD/cache"
PY_TARBALL="cpython-3.12.7+20241016-x86_64-pc-windows-msvc-install_only.tar.gz"
PY_URL="https://github.com/astral-sh/python-build-standalone/releases/download/20241016/$PY_TARBALL"
PY_SHA256="f05531bff16fa77b53be0776587b97b466070e768e6d5920894de988bdcd547a"
command -v makensis >/dev/null || { echo "Falta makensis (apt install nsis)"; exit 1; }
mkdir -p "$CACHE"; rm -rf "$PAYLOAD"; mkdir -p "$PAYLOAD/app"
# Reutiliza cache do instalador do OS se existir (evita download grande).
ALT="$HOME/workspace/github/cao-wininst-wt/installer/build/cache/$PY_TARBALL"
[ -f "$CACHE/$PY_TARBALL" ] || { [ -f "$ALT" ] && cp "$ALT" "$CACHE/" || curl -fL -o "$CACHE/$PY_TARBALL" "$PY_URL"; }
echo "$PY_SHA256  $CACHE/$PY_TARBALL" | sha256sum -c -
tar xzf "$CACHE/$PY_TARBALL" -C "$PAYLOAD"
rm -rf "$PAYLOAD/python/Lib/test" "$PAYLOAD/python/Lib/idlelib" \
       "$PAYLOAD/python/Lib/turtledemo" "$PAYLOAD/python/Lib/ensurepip"
find "$PAYLOAD/python" -name "*.pdb" -delete
cp cao_tools.py cao_tools_core.py README.md "$PAYLOAD/app/"
python3 - <<'PY'
from PIL import Image
icon = Image.open("../site/app/icons/icon-512.png").convert("RGBA")
icon.save("build/payload/cao-tools.ico",
          sizes=[(16,16),(32,32),(48,48),(64,64),(128,128),(256,256)])
print("cao-tools.ico criado")
PY
makensis -DPAYLOAD="build\\payload" -DOUTFILE="build\\C_A-Tools-Setup.exe" cao-tools.nsi
# Sem assinatura self-signed (29 dez 2026): parece duvidoso e nao cala
# o SmartScreen. Rota SignPath + reputacao; SHA-256 ao lado do exe.
echo "C_A Tools por assinar (sem self-signed; rota SignPath)."
( cd "$BUILD" && sha256sum C_A-Tools-Setup.exe > C_A-Tools-Setup.exe.sha256 )
ls -lh "$BUILD/C_A-Tools-Setup.exe"; sha256sum "$BUILD/C_A-Tools-Setup.exe"
