#!/usr/bin/env bash
# Constrói o instalador Windows do C_A OS (C_A-OS-Setup-0.1.exe) em Linux.
#
# Requer: makensis (pacote nsis), curl, tar, python3 com Pillow e pip.
# O .exe final fica em installer/build/ (gitignored, nunca commitar:
# publica-se como asset de uma release do GitHub — ver README.md).
#
# Python incluído: python-build-standalone (Astral) 3.12.7 x86_64 Windows,
# porque o Python "embeddable" oficial do python.org NÃO traz o tkinter
# de que o ambiente de trabalho do C_A OS precisa. Esta build traz
# tkinter/Tcl-Tk e pythonw.exe. Versão e hash fixos abaixo.
set -euo pipefail

cd "$(dirname "$0")"
REPO_ROOT="$(cd .. && pwd)"
BUILD="$PWD/build"
PAYLOAD="$BUILD/payload"
CACHE="$BUILD/cache"

PY_RELEASE="20241016"
PY_VERSION="3.12.7"
PY_TARBALL="cpython-${PY_VERSION}+${PY_RELEASE}-x86_64-pc-windows-msvc-install_only.tar.gz"
PY_URL="https://github.com/astral-sh/python-build-standalone/releases/download/${PY_RELEASE}/${PY_TARBALL}"
PY_SHA256="f05531bff16fa77b53be0776587b97b466070e768e6d5920894de988bdcd547a"

command -v makensis >/dev/null || { echo "Falta o makensis (sudo apt install nsis)"; exit 1; }

mkdir -p "$CACHE"
rm -rf "$PAYLOAD"
mkdir -p "$PAYLOAD/app"

# --- Python para Windows (com tkinter) -----------------------------------
if [ ! -f "$CACHE/$PY_TARBALL" ]; then
  echo "A descarregar Python ${PY_VERSION} para Windows..."
  curl -fL -o "$CACHE/$PY_TARBALL" "$PY_URL"
fi
echo "$PY_SHA256  $CACHE/$PY_TARBALL" | sha256sum -c -
tar xzf "$CACHE/$PY_TARBALL" -C "$PAYLOAD"
# Emagrecer: testes e idle não são precisos no instalador.
rm -rf "$PAYLOAD/python/Lib/test" "$PAYLOAD/python/Lib/idlelib" \
       "$PAYLOAD/python/Lib/turtledemo" "$PAYLOAD/python/Lib/ensurepip"
find "$PAYLOAD/python" -name "*.pdb" -delete

# --- Dependências (wheels Windows) ---------------------------------------
echo "A descarregar Pillow e cryptography (wheels win_amd64)..."
python3 -m pip download --quiet --dest "$CACHE/wheels" \
  --platform win_amd64 --python-version 312 --implementation cp \
  --only-binary=:all: "Pillow>=11.3" "cryptography>=42.0"
for wheel in "$CACHE"/wheels/*.whl; do
  python3 -m zipfile -e "$wheel" "$PAYLOAD/python/Lib/site-packages"
done

# --- Código do C_A OS (só o sistema, sem site nem testes) ----------------
OS_SRC="$REPO_ROOT/cao_atrevido_os"
cp "$OS_SRC/main.py" "$OS_SRC/firebase_config.json" "$OS_SRC/admin_email.txt" \
   "$OS_SRC/bootlogo.png" "$OS_SRC/requirements.txt" "$OS_SRC/README.md" \
   "$OS_SRC/SECURITY.md" "$PAYLOAD/app/"
cp -r "$OS_SRC/caoatrevido_os" "$OS_SRC/assets" "$OS_SRC/icons" "$PAYLOAD/app/"
find "$PAYLOAD/app" -name "__pycache__" -type d -exec rm -rf {} + 2>/dev/null || true

# --- Arrancadores ---------------------------------------------------------
cat > "$PAYLOAD/C_A OS.bat" <<'BAT'
@echo off
cd /d "%~dp0app"
start "" "%~dp0python\pythonw.exe" main.py
BAT
cat > "$PAYLOAD/C_A OS Terminal.bat" <<'BAT'
@echo off
cd /d "%~dp0app"
"%~dp0python\python.exe" main.py --terminal
pause
BAT
# NSIS/Windows preferem CRLF nos .bat.
python3 - <<'PY'
import pathlib
for name in ("C_A OS.bat", "C_A OS Terminal.bat"):
    p = pathlib.Path("build/payload") / name
    p.write_bytes(p.read_bytes().replace(b"\n", b"\r\n"))
PY

# --- Ícone .ico a partir do ícone da app ---------------------------------
python3 - <<'PY'
from PIL import Image
icon = Image.open("../site/app/icons/icon-512.png").convert("RGBA")
icon.save("build/payload/cao-os.ico",
          sizes=[(16, 16), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
print("cao-os.ico criado")
PY

# --- Compilar o instalador ------------------------------------------------
makensis -DPAYLOAD="build\\payload" -DOUTFILE="build\\C_A-OS-Setup-0.1.exe" cao-os.nsi

# --- Assinar (opcional, certificado fora do repo) --------------------------
# Se existir o certificado self-signed da C_A Studios em
# ~/workspace/cao-signing/ (nunca commitar a chave privada!), assina o
# .exe com osslsigncode. Sem certificado, o instalador sai por assinar.
# Ver README.md: self-signed prova integridade/editor nas propriedades,
# mas o SmartScreen continua a avisar (só um certificado OV/EV pago +
# reputação o calam).
SIGN_DIR="${CAO_SIGN_DIR:-$HOME/workspace/cao-signing}"
if command -v osslsigncode >/dev/null \
   && [ -f "$SIGN_DIR/cao-studios.crt" ] && [ -f "$SIGN_DIR/cao-studios.key" ]; then
  echo "A assinar o instalador (self-signed C_A Studios)..."
  osslsigncode sign -certs "$SIGN_DIR/cao-studios.crt" \
    -key "$SIGN_DIR/cao-studios.key" -n "C_A OS" \
    -i "https://caoos.netlify.app" -h sha256 \
    -in "$BUILD/C_A-OS-Setup-0.1.exe" -out "$BUILD/C_A-OS-Setup-0.1-signed.exe"
  mv "$BUILD/C_A-OS-Setup-0.1-signed.exe" "$BUILD/C_A-OS-Setup-0.1.exe"
  osslsigncode verify -CAfile "$SIGN_DIR/cao-studios.crt" \
    "$BUILD/C_A-OS-Setup-0.1.exe" | grep -E "Signature verification|Succeeded"
else
  echo "Sem certificado em $SIGN_DIR — instalador por assinar."
fi

ls -lh "$BUILD/C_A-OS-Setup-0.1.exe"
file "$BUILD/C_A-OS-Setup-0.1.exe" || true
echo "Pronto: installer/build/C_A-OS-Setup-0.1.exe"
