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
# Teclado PT por defeito; escolha PT/US guardada em
# ~/.config/cao-shell.json (Definições > Hora e idioma).
CAO_KB="pt"
if [ -f "$HOME/.config/cao-shell.json" ]; then
    CAO_KB=$(python3 -c "import json,sys; print(json.load(open(sys.argv[1])).get('keyboard_layout','pt'))" "$HOME/.config/cao-shell.json" 2>/dev/null || echo pt)
fi
case "$CAO_KB" in pt|us) ;; *) CAO_KB="pt" ;; esac
setxkbmap "$CAO_KB" 2>/dev/null || setxkbmap pt 2>/dev/null || true
openbox &
# Fase 41: fechar o splash so agora, retendo a imagem ate o
# X/shell desenhar (sem terminal visivel pelo meio).
plymouth quit --retain-splash 2>/dev/null || true
# Fase 24: apps de arranque XDG do utilizador/sistema, uma vez
# por sessao (cao-arranque executar; marcador no runtime dir).
# Em segundo plano para atrasos nao bloquearem o shell.
cao-arranque executar >/tmp/cao-arranque.log 2>&1 &
touch /tmp/cao-grafico-ok
cao-recuperar sucesso >/dev/null 2>&1 || true
exec cao-shell
