#!/bin/sh
set -eu

PLIST="$HOME/Library/LaunchAgents/com.castudios.caoatrevido-os.plist"
DOMAIN="gui/$(id -u)"
launchctl bootout "$DOMAIN" "$PLIST" >/dev/null 2>&1 || true
if [ -f "$PLIST" ]; then
    rm -f "$PLIST"
    printf '%s\n' 'Inicialização automática do C_A OS removida.'
else
    printf '%s\n' 'O LaunchAgent do C_A OS não está instalado.'
fi