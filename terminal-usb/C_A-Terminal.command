#!/bin/sh
# C_A Terminal Portatil USB - macOS/Linux, sem instalar, sem autorun
cd "$(dirname "$0")" || exit 1
exec python3 cao_terminal.py "$@"
