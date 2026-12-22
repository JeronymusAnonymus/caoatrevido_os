#!/bin/sh
# Binarios unicos, sem dependencias (runtime embutido). Saida: dist/
set -e; cd "$(dirname "$0")"; mkdir -p dist
bun build src/main.ts --compile --target=bun-windows-x64 --outfile dist/C_A-OS-Installer-windows-x64.exe
bun build src/main.ts --compile --target=bun-darwin-arm64 --outfile dist/C_A-OS-Installer-macos-arm64
bun build src/main.ts --compile --target=bun-darwin-x64 --outfile dist/C_A-OS-Installer-macos-x64
bun build src/main.ts --compile --target=bun-linux-x64 --outfile dist/C_A-OS-Installer-linux-x64
