#!/bin/sh
# Sessão gráfica C_A OS: Openbox por baixo do shell do C_A
# (dock/menus/Launchpad estilo Tahoe). Sair do shell termina o X.
export LANG=pt_PT.UTF-8
xsetroot -solid "#1a0f08" 2>/dev/null || true
export XDG_RUNTIME_DIR="${XDG_RUNTIME_DIR:-/run/user/$(id -u)}"
if [ ! -d "$XDG_RUNTIME_DIR" ]; then
    XDG_RUNTIME_DIR="/tmp/cao-runtime-$(id -u)"
    export XDG_RUNTIME_DIR
    mkdir -p "$XDG_RUNTIME_DIR" && chmod 700 "$XDG_RUNTIME_DIR"
fi
# Sessão D-Bus + som PipeWire (na live o bus de utilizador do systemd
# pode não existir; arrancar à mão é o caminho fiável).
if command -v dbus-launch >/dev/null 2>&1; then
    eval "$(dbus-launch --sh-syntax)"
fi
systemctl --user start pipewire wireplumber pipewire-pulse 2>/dev/null || {
    pipewire >/tmp/cao-pipewire.log 2>&1 &
    sleep 1
    wireplumber >/tmp/cao-wireplumber.log 2>&1 &
    pipewire-pulse >/tmp/cao-pipewire-pulse.log 2>&1 &
}
openbox &
# Fase 24: apps de arranque XDG do utilizador/sistema, uma vez
# por sessao (cao-arranque executar; marcador no runtime dir).
# Em segundo plano para atrasos nao bloquearem o shell.
cao-arranque executar >/tmp/cao-arranque.log 2>&1 &
exec cao-shell
