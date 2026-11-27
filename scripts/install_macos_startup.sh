#!/bin/sh
set -eu

PROJECT_ROOT=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
VENV_PYTHON="$PROJECT_ROOT/.venv-macos/bin/python"
if [ "$(uname -s)" != "Darwin" ]; then
    printf '%s\n' 'Este instalador é apenas para macOS.' >&2
    exit 1
fi
if [ ! -x "$VENV_PYTHON" ]; then
    printf '%s\n' 'Execute primeiro: sh scripts/setup_macos.sh' >&2
    exit 1
fi
if ! "$VENV_PYTHON" -c 'import tkinter, ttkbootstrap' >/dev/null 2>&1; then
    printf '%s\n' 'O ambiente macOS precisa de Tkinter e ttkbootstrap funcionais.' >&2
    printf '%s\n' 'Execute novamente: sh scripts/setup_macos.sh' >&2
    exit 1
fi

cd "$PROJECT_ROOT"
"$VENV_PYTHON" -m caoatrevido_os.platform_startup "$VENV_PYTHON" "$PROJECT_ROOT"
PLIST="$HOME/Library/LaunchAgents/com.castudios.caoatrevido-os.plist"
DOMAIN="gui/$(id -u)"
launchctl bootout "$DOMAIN" "$PLIST" >/dev/null 2>&1 || true
launchctl bootstrap "$DOMAIN" "$PLIST"
printf '%s\n' 'C_A OS abrirá ao entrar nesta conta do macOS.'