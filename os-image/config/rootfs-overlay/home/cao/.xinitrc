#!/bin/sh
# Sessão gráfica C_A OS: Openbox por baixo do shell do C_A
# (dock/menus/Launchpad estilo Tahoe). Sair do shell termina o X.
# Lingua da sessao: escolha guardada em ~/.config/cao/idioma.json
# (Definições > Hora e idioma / cao-idiomas definir). pt -> pt_PT,
# en e restantes -> en_GB (shell completo em PT/EN; outras linguas
# usam o shell em ingles). Sem escolha: respeita um LANG ja posto
# (ex.: live/instalador em ingles) e so depois cai para pt_PT.
CAO_IDIOMA=""
if [ -f "$HOME/.config/cao/idioma.json" ]; then
    CAO_IDIOMA=$(python3 -c "import json,sys; print(json.load(open(sys.argv[1])).get('codigo',''))" "$HOME/.config/cao/idioma.json" 2>/dev/null || echo "")
fi
case "$CAO_IDIOMA" in
    pt*) export LANG=pt_PT.UTF-8 ;;
    ?*)  export LANG=en_GB.UTF-8 ;;
    *)   export LANG="${LANG:-pt_PT.UTF-8}" ;;
esac
export LC_ALL="$LANG"
# 27.12.44: apps/portal detetam o desktop C_A, nao generico.
export XDG_CURRENT_DESKTOP=C_A
export DESKTOP_SESSION=cao
export XDG_SESSION_DESKTOP=cao
# 27.12.31: esperar o servidor X aceitar ligacoes antes de
# abrir janelas. Sem isto, numa maquina lenta o shell podia
# arrancar antes de o X estar pronto e morrer com "nao
# consegue ligar ao servidor X". Max ~5s; se mesmo assim nao
# responder, regista e continua (o supervisor do shell trata).
if command -v xset >/dev/null 2>&1; then
    CAO_X_ESPERA=0
    while ! xset q >/dev/null 2>&1 && [ "$CAO_X_ESPERA" -lt 25 ]; do
        sleep 0.2; CAO_X_ESPERA=$((CAO_X_ESPERA + 1))
    done
    if ! xset q >/dev/null 2>&1; then
        # 27.12.34: cookie/XAUTHORITY velho faz TODOS os clientes
        # dizerem "nao consegue ligar ao servidor X" com o X vivo.
        # Se sem XAUTHORITY liga, larga o cookie velho.
        if env -u XAUTHORITY xset q >/dev/null 2>&1; then
            unset XAUTHORITY
            echo "$(date '+%F %T') xinitrc: XAUTHORITY velho largado, X ligou" >>/tmp/cao-shell.log 2>/dev/null || true
        else
            echo "$(date '+%F %T') xinitrc: X nao respondeu em 5s (DISPLAY=${DISPLAY:-?})" >>/tmp/cao-shell.log 2>/dev/null || true
        fi
    fi
fi
xsetroot -solid "#2a1206" 2>/dev/null || true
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
# Cofre de chaves da sessao (27.12.13): sem isto o Chromium nao
# guarda cookies e a sessao nao fica iniciada. Desbloqueado com
# o login, sem pedir segunda palavra-passe.
if command -v gnome-keyring-daemon >/dev/null 2>&1; then
    eval "$(gnome-keyring-daemon --start --components=secrets,pkcs11 2>/dev/null)"
    export GNOME_KEYRING_CONTROL SSH_AUTH_SOCK
fi
# 27.12.41: som/chamadas. Portal incluido (permissao de microfone
# das apps Flatpak) e socket PulseAudio explicito: sem isto o
# Discord abria mas a chamada ficava sem audio mesmo com o device
# certo escolhido dentro dele.
systemctl --user start pipewire wireplumber pipewire-pulse xdg-desktop-portal 2>/dev/null || {
    pipewire >/tmp/cao-pipewire.log 2>&1 &
    wireplumber >/tmp/cao-wireplumber.log 2>&1 &
    pipewire-pulse >/tmp/cao-pipewire-pulse.log 2>&1 &
    xdg-desktop-portal >/tmp/cao-portal.log 2>&1 &
}
CAO_AUDIO_ESPERA=0
while [ ! -S "$XDG_RUNTIME_DIR/pulse/native" ] && [ "$CAO_AUDIO_ESPERA" -lt 15 ]; do
    sleep 0.2; CAO_AUDIO_ESPERA=$((CAO_AUDIO_ESPERA + 1))
done
if [ -S "$XDG_RUNTIME_DIR/pulse/native" ]; then
    export PULSE_SERVER="unix:$XDG_RUNTIME_DIR/pulse/native"
fi
cao-audio preparar-sessao >/tmp/cao-audio.log 2>&1 || true
# Teclado PT por defeito; escolha PT/US guardada em
# ~/.config/cao-shell.json (Definições > Hora e idioma).
CAO_KB="pt"
if [ -f "$HOME/.config/cao-shell.json" ]; then
    CAO_KB=$(python3 -c "import json,sys; print(json.load(open(sys.argv[1])).get('keyboard_layout','pt'))" "$HOME/.config/cao-shell.json" 2>/dev/null || echo pt)
fi
case "$CAO_KB" in pt|us) ;; *) CAO_KB="pt" ;; esac
setxkbmap "$CAO_KB" 2>/dev/null || setxkbmap pt 2>/dev/null || true
openbox &
# Big Update: sem sessoes live. Arrancando da pen (boot=live) e
# fora de recuperacao, abre SO o instalador (uma janela escura:
# idioma/teclado/conta/rede/privacidade/instalar). O desktop
# completo so existe depois de instalado no disco.
if grep -q "boot=live" /proc/cmdline 2>/dev/null && \
   ! grep -q "cao.mode=recovery" /proc/cmdline 2>/dev/null; then
    cao-instalar-gui >>/tmp/cao-instalar-gui.log 2>&1
    exit 0
fi
# 27.12.28: compositor picom (xrender, leve) para o Liquid
# Glass transparente ser real (Launcher 2.0.2 e janelas alpha).
# Sem picom, as janelas ficam opacas - nunca bloqueia a sessao.
if command -v picom >/dev/null 2>&1; then
    picom --backend xrender >/tmp/cao-picom.log 2>&1 &
fi
# 27.12.11: Plymouth fica ate ao shell desenhar o primeiro
# ecra (lock/splash) e fechar ele proprio com --retain-splash.
# Fechar aqui = ecra preto ate aparecer o rato.
# Fase 24: apps de arranque XDG do utilizador/sistema, uma vez
# por sessao (cao-arranque executar; marcador no runtime dir).
# Em segundo plano para atrasos nao bloquearem o shell.
cao-arranque executar >/tmp/cao-arranque.log 2>&1 &
# Supervisor do desktop (27.12.11): se o shell crashar, volta
# a abrir sozinho (ate 10x, pausa curta) em vez de cair para
# ecra preto/terminal. Sair normal (rc 0) termina a sessao.
# /tmp/cao-grafico-ok so e marcado pelo shell apos desenhar.
TENTATIVAS=0
while :; do
    cao-shell >>/tmp/cao-shell.log 2>&1
    RC=$?
    [ "$RC" -eq 0 ] && break
    TENTATIVAS=$((TENTATIVAS + 1))
    echo "$(date '+%F %T') cao-shell crash rc=$RC tentativa=$TENTATIVAS" >>/tmp/cao-shell.log
    [ "$TENTATIVAS" -ge 10 ] && break
    # 27.12.26: crash do DESKTOP mostra o ecra azul do Cao
    # triste (cao-bsod, Cao32). So aqui, na sessao grafica:
    # no terminal nao aparece. Enter/contagem volta ao
    # desktop; T sai para o terminal; R abre a recuperacao.
    cao-bsod --rc "$RC" --tentativa "$TENTATIVAS"
    BRC=$?
    if [ "$BRC" -eq 3 ]; then break; fi
    if [ "$BRC" -eq 4 ]; then
        cao-recuperar falha bsod || true
        break
    fi
done
exit "$RC"
